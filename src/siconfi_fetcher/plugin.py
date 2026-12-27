"""Typer plugin for quantilica-cli integration."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import resource
import signal
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from quantilica.cli.sdk import CheckPlanItem, FetcherApp, make_resolve_groups
from quantilica.core.exceptions import FetchError
from quantilica.core.http import HttpClient
from quantilica.core.manifests import read_manifest_sidecar
from quantilica.core.registry import FetcherInfo
from quantilica.core.sync import FreshnessPolicy

from .backfill import (
    DIAS_DE_REENVIO,
    DIAS_DE_REENVIO_MINIMO,
    INTERVALO_RECONSULTA_HORAS,
    FonteIndisponivel,
    Interrompido,
    Parada,
    ResultadoBackfill,
    executar_msc,
    prazo_de,
)
from .bruto import (
    conferido_sem_linhas,
    gravar_versao,
    limpar_sem_linhas,
    registrar_sem_linhas,
    ultima_versao,
    verificado_em,
)
from .catalog import GROUP_ALIASES, GROUPS, a_publicar, list_datasets
from .client import SiconfiApi, siconfi_client
from .coleta import (
    Ente,
    coletar,
    consultas_da_entrada,
    entes_de,
    escopo_fase1,
    ordem_do_backfill,
)
from .storage import DataRepository

__all__ = ["JANELAS", "SiconfiFetcherApp", "app", "fetcher"]

JANELA_CURTA = dt.timedelta(hours=20)
JANELAS: dict[str, tuple[dt.timedelta, dt.timedelta]] = {
    # dataset: (período recente, período antigo)
    "entes": (JANELA_CURTA, JANELA_CURTA),
    "extrato-entregas": (JANELA_CURTA, JANELA_CURTA),
    "dca": (dt.timedelta(days=7), dt.timedelta(days=30)),
    "rreo": (dt.timedelta(days=7), dt.timedelta(days=30)),
    "rgf": (dt.timedelta(days=7), dt.timedelta(days=30)),
}
"""Quanto tempo um bruto conferido vale sem nova consulta, por dataset: a API não manda
``ETag`` nem ``Last-Modified``, então o frescor é por idade. Período recente: o ano
corrente e o anterior; o resto (anos fechados) muda pouco, por retificação, e leva
um deslocamento fixo por entrada (``ESPALHAMENTO``)."""

ESPALHAMENTO = 0.15
"""Fração da janela dos anos fechados que cada entrada soma ou subtrai (de forma
fixa por identificador), para que as reconferências não venham todas juntas na
mesma execução depois da primeira carga."""

FOLGA_DA_JANELA = dt.timedelta(hours=6)
"""Descontada de toda janela: uma tarefa agendada na mesma cadência da janela começa
alguns minutos ou horas antes ou depois do horário da execução anterior, e sem a folga
a reconferência só ocorreria por acaso."""

RAZAO_RECENTE = "verificado-recentemente"
RAZAO_SEM_MUDANCA = "sem-mudanca"
RAZAO_SEM_LINHAS = "sem-linhas"
ENCOLHIMENTO_MINIMO = 0.8
ENCOLHIMENTO_AMOSTRA = 50


def path_builder(
    output_dir: Path, entry: dict[str, Any], last_modified: dt.date | None
) -> Path:
    """Build local storage path for a dataset entry."""
    return DataRepository(output_dir).path_for_entry(entry, last_modified=last_modified)


class SiconfiFetcherApp(FetcherApp):
    """``FetcherApp`` da API do SICONFI.

    A API não tem ``HEAD`` útil nem ``ETag``: o ``check`` decide pelo bruto local
    (idade da última conferência, por dataset) e o ``download_entry`` consulta a API
    para os entes do recorte (54: estados, DF e capitais), grava o JSONL e só guarda
    versão nova quando o conteúdo mudou.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.agora: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC)
        self._entes: list[Ente] | None = None
        self._lock = threading.Lock()
        self._pulados: dict[Path, str] = {}

    def hoje(self) -> dt.date:
        """Hoje, pelo relógio do app (os testes o trocam)."""
        return self.agora().date()

    def api_por_thread(self) -> SiconfiApi:
        """Uma API com cliente próprio (keep-alive) que compartilha o ritmo do host."""
        base = cast(HttpClient, self.client)
        return SiconfiApi(self._clone_http_client(base))

    # -- API -----------------------------------------------------------------

    def api(self) -> SiconfiApi:
        """A API pelo cliente HTTP corrente (cada thread do ``sync`` tem o seu)."""
        return SiconfiApi(cast(HttpClient, self.client))

    def entes(self) -> list[Ente]:
        """Todos os entes (uma consulta por execução)."""
        with self._lock:
            if self._entes is None:
                self._entes = entes_de(self.api().linhas("entes"))
            return self._entes

    # -- frescor ---------------------------------------------------------------

    def _janela(self, entry: dict[str, Any]) -> dt.timedelta:
        recente, antigo = JANELAS[str(entry["group"])]
        ano = entry.get("year")
        if ano is None or int(ano) >= self.hoje().year - 1:
            return recente
        return antigo + self._deslocamento(entry, antigo)

    @staticmethod
    def _deslocamento(entry: dict[str, Any], janela: dt.timedelta) -> dt.timedelta:
        """Deslocamento estável (hash do id da entrada) de até ``ESPALHAMENTO``."""
        resumo = hashlib.sha256(str(entry["id"]).encode("utf-8")).digest()
        fracao = int.from_bytes(resumo[:8], "big") / 2**64  # [0, 1)
        return janela * ((2 * fracao - 1) * ESPALHAMENTO)

    def _razao_de_pular(self, entry: dict[str, Any], output_dir: Path) -> str | None:
        modelo = self.path_builder(output_dir, entry, None)
        versao = ultima_versao(modelo.parent, modelo.name)
        manifest = read_manifest_sidecar(versao) if versao is not None else None
        conferido = verificado_em(manifest) if manifest is not None else None
        sem_linhas = conferido_sem_linhas(modelo.parent, modelo.name)
        razao = RAZAO_RECENTE
        if sem_linhas is not None and (conferido is None or sem_linhas > conferido):
            conferido, razao = sem_linhas, RAZAO_SEM_LINHAS
        if conferido is None:
            return None
        idade = self.agora() - conferido
        return razao if idade < self._janela(entry) - FOLGA_DA_JANELA else None

    def check_entry(self, entry: dict[str, Any], output_dir: Path) -> CheckPlanItem:
        """Veredito sem requisição: pelo bruto local (ver a docstring da classe)."""
        eid = str(entry.get("id", "unknown"))
        local = self.path_builder(output_dir, entry, None)
        existente = ultima_versao(local.parent, local.name)
        if not entry.get("download", True):
            acao, razao = "skip-up-to-date", f"nao-baixa: {entry.get('download_note')}"
        elif razao_pular := self._razao_de_pular(entry, output_dir):
            acao, razao = "skip-up-to-date", razao_pular
        elif existente is None:
            acao, razao = "download", "not-present"
        else:
            acao, razao = "download", "janela-de-revalidacao"
        return CheckPlanItem(
            dataset=str(entry.get("group") or eid),
            id=eid,
            url=str(entry["url"]),
            partition=str(entry["year"]) if entry.get("year") is not None else None,
            local_path=str(existente or local),
            remote_etag=None,
            remote_last_modified=None,
            remote_size=None,
            local_exists=existente is not None,
            action=acao,
            reason=razao,
            entry=dict(entry),
        )

    # -- sync ----------------------------------------------------------------

    def download_entry(
        self,
        entry: dict[str, Any],
        output_dir: Path,
        *,
        dry_run: bool = False,
        progress: Any = None,
        force: bool = False,
    ) -> Path:
        """Consulta a API para a entrada e grava o JSONL se o dado mudou.

        A conferência é carimbada com o instante em que a consulta começou, não com o
        fim da coleta: assim a idade da conferência não perde a duração da coleta.
        """
        inicio = self.agora()
        destino = self.path_builder(output_dir, entry, self.hoje())
        if dry_run or not entry.get("download", True):
            return destino
        if not force:
            razao = self._razao_de_pular(entry, output_dir)
            if razao:
                existente = ultima_versao(destino.parent, destino.name)
                with self._lock:
                    self._pulados[existente or destino] = razao
                return existente or destino
        if progress is not None:
            progress(0, 0)
        dataset = str(entry["group"])
        ano = entry.get("year")
        entes = [] if dataset == "entes" else escopo_fase1(self.entes())
        consultas = consultas_da_entrada(
            dataset,
            entes,
            ano=None if ano is None else int(ano),
            periodo=entry.get("periodo"),
        )
        rows = coletar(self.api(), consultas)
        modelo = self.path_builder(output_dir, entry, None)
        anterior = ultima_versao(modelo.parent, modelo.name)
        self._guardar_encolhimento(entry, anterior, rows, force=force)
        if not rows:
            # a fonte ainda não publicou: a conferência fica anotada (sem criar dado)
            registrar_sem_linhas(modelo.parent, modelo.name, inicio)
            with self._lock:
                self._pulados[destino] = RAZAO_SEM_LINHAS
            return destino
        limpar_sem_linhas(modelo.parent, modelo.name)
        gravado = gravar_versao(
            destino,
            rows,
            dataset_id=dataset,
            url=str(entry["url"]),
            source_id=self.source_id,
            producer=self.name,
            metadata={"consultas": len(consultas)},
            agora=inicio,
        )
        if gravado.status == "unchanged":
            with self._lock:
                self._pulados[gravado.path] = RAZAO_SEM_MUDANCA
        elif progress is not None:
            tamanho = gravado.path.stat().st_size
            progress(tamanho, tamanho)
        return gravado.path

    def _guardar_encolhimento(
        self,
        entry: dict[str, Any],
        anterior: Path | None,
        rows: list[dict[str, Any]],
        *,
        force: bool,
    ) -> None:
        """Recusa a resposta vazia ou muito menor que a versão vigente."""
        manifest = read_manifest_sidecar(anterior) if anterior is not None else None
        antes = int(manifest.metadata.get("linhas", 0)) if manifest else 0
        if not antes:
            if (
                not rows
                and entry.get("year") is not None
                and not a_publicar(
                    str(entry["group"]),
                    int(entry["year"]),
                    entry.get("periodo"),
                    self.hoje(),
                )
            ):
                raise FetchError(
                    f"{entry['id']}: a fonte devolveu zero linhas para um período "
                    "já fechado"
                )
            return
        if not rows:
            raise FetchError(
                f"{entry['id']}: a fonte devolveu zero linhas e a versão vigente "
                f"tem {antes}; mantida"
            )
        if (
            not force
            and antes >= ENCOLHIMENTO_AMOSTRA
            and len(rows) < ENCOLHIMENTO_MINIMO * antes
        ):
            raise FetchError(
                f"{entry['id']}: a fonte devolveu {len(rows)} linhas e a versão "
                f"vigente tem {antes}; mantida (use --force se a redução é real)"
            )

    def download_skip_reason(self, entry: dict[str, Any], path: Path) -> str | None:
        """Entrada que não baixa nada novo não conta como baixada."""
        if not entry.get("download", True):
            return str(entry.get("download_note") or "nao-baixa")
        with self._lock:
            return self._pulados.pop(Path(path), None)


resolve_groups = make_resolve_groups(GROUPS, GROUP_ALIASES)

fetcher = SiconfiFetcherApp(
    name="siconfi",
    help=(
        "Coletor e conversor Lake Hive dos dados do SICONFI (entes, extrato de "
        "entregas, DCA, RREO, RGF e MSC)"
    ),
    info=FetcherInfo(
        id="siconfi",
        nome="Tesouro Nacional - SICONFI (finanças de estados e municípios)",
        orgao="Secretaria do Tesouro Nacional (STN/MF)",
        licenca=(
            "Sem licença declarada; dados públicos pela Lei 12.527/2011 "
            "(LAI) e Decreto 8.777/2016"
        ),
        homepage="https://siconfi.tesouro.gov.br",
        cadencia="monthly",
        dominio="fiscal",
    ),
    groups_dict=GROUPS,
    aliases_dict=GROUP_ALIASES,
    list_datasets=list_datasets,
    path_builder=path_builder,
    default_output=Path("/data/siconfi"),
    client=siconfi_client(),
    freshness_policy=FreshnessPolicy.REMOTE_ONLY,
    default_modified_source="coleta",
)
fetcher.resolve_groups = make_resolve_groups(
    GROUPS, {a: list(g) for a, g in GROUP_ALIASES.items()}
)


def convert(
    input_dir: Path,
    lake_dir: Path,
    *,
    dataset: list[str] | None = None,
    force: bool = False,
) -> Any:
    """Converte arquivos brutos de siconfi para o lake Hive (Parquet)."""
    try:
        from siconfi_fetcher import lake
    except ImportError as exc:
        # Segue ImportError: é o que o `convert` e o `pipeline` do SDK tratam (saída 1
        # com a instrução de instalação); outro tipo escaparia com traceback.
        raise ImportError(
            "Conversão para o lake requer o extra 'analysis'. "
            "Instale com: quantilica install siconfi --extra analysis"
        ) from exc
    return lake.converter.convert(input_dir, lake_dir, datasets=dataset, force=force)


fetcher.command_convert(convert)
fetcher.command_pipeline(convert)


def _resumo(resultado: ResultadoBackfill, saida: Path) -> dict[str, Any]:
    pico_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    horas = max(resultado.segundos, 1e-9) / 3600
    mb = (resultado.bytes_jornal + resultado.bytes_bruto) / 1e6
    return {
        "saida": str(saida),
        "motivo_da_parada": resultado.motivo_da_parada,
        "segundos": round(resultado.segundos, 1),
        "unidades_consultadas": resultado.unidades,
        "unidades_ja_feitas": resultado.unidades_ja_feitas,
        "grupos_fechados": resultado.grupos_concluidos,
        "grupos_do_ano_corrente": resultado.grupos_abertos,
        "grupos_com_falha": len(resultado.falhas),
        "linhas": resultado.linhas,
        "mb_jornal": round(resultado.bytes_jornal / 1e6, 2),
        "mb_bruto": round(resultado.bytes_bruto / 1e6, 2),
        "mb_por_hora": round(mb / horas, 1),
        "requisicoes_por_hora": round(resultado.unidades / horas, 0),
        "rss_pico_mb": round(pico_kb / 1024, 1),
    }


@fetcher.app.command("backfill", help="Carga histórica com checkpoint (MSC)")
def backfill(
    msc: Annotated[
        bool,
        typer.Option(
            "--msc", help="Matriz de Saldos Contábeis (movimento e saldo de janeiro)"
        ),
    ] = False,
    output: Annotated[
        Path | None, typer.Option("-o", "--output", help="Diretório de saída")
    ] = None,
    ate: Annotated[
        str | None,
        typer.Option("--ate", help="Para ao chegar a HH:MM (horário local)"),
    ] = None,
    max_minutos: Annotated[
        float | None,
        typer.Option("--max-minutos", help="Para depois de N minutos"),
    ] = None,
    ente: Annotated[
        list[int] | None,
        typer.Option("--ente", help="Só estes entes (código IBGE); repetível"),
    ] = None,
    ano_inicio: Annotated[
        int, typer.Option("--ano-inicio", help="Primeiro ano da carga")
    ] = 2019,
    ano_fim: Annotated[
        int | None, typer.Option("--ano-fim", help="Último ano (padrão: o corrente)")
    ] = None,
    dias_de_reenvio: Annotated[
        int,
        typer.Option(
            "--dias-de-reenvio",
            min=0,
            help=(
                "Dias depois do fim de um mês em que o vazio ainda é 'não entregue'; "
                "o ano só fecha depois que dezembro passou deles"
            ),
        ),
    ] = DIAS_DE_REENVIO,
    aceitar_prazo_curto: Annotated[
        bool,
        typer.Option(
            "--aceitar-prazo-curto",
            help=(
                f"Permite --dias-de-reenvio abaixo de {DIAS_DE_REENVIO_MINIMO}: um "
                "prazo curto fecha grupos que não reabrem"
            ),
        ),
    ] = False,
    intervalo_reconsulta_horas: Annotated[
        float,
        typer.Option(
            "--intervalo-reconsulta-horas",
            min=0,
            help="Não refaz a consulta vazia feita há menos de N horas",
        ),
    ] = INTERVALO_RECONSULTA_HORAS,
    workers: Annotated[
        int,
        typer.Option(
            "--workers",
            min=1,
            max=4,
            help="Consultas em voo ao mesmo tempo (o ritmo segue 1 requisição por s)",
        ),
    ] = 3,
    resume: Annotated[
        bool,
        typer.Option("--resume/--restart", help="Retomar do checkpoint ou reiniciar"),
    ] = True,
    resumo_json: Annotated[
        Path | None,
        typer.Option("--resumo-json", help="Grava o resumo da execução neste JSON"),
    ] = None,
    verbose: Annotated[bool, typer.Option("--verbose", help="Logs detalhados")] = False,
) -> None:
    """Carga histórica da MSC: 54 entes primeiro, depois municípios por população.

    O estado fica em ``<saída>/.backfill/`` (jornal por unidade e ``msc.json``); a
    retomada nunca repete nem duplica linha. ``SIGTERM`` e ``SIGINT`` param limpo.
    Saída 0: carga completa, fatia terminada (``--ate``, ``--max-minutos``) ou
    ``SIGTERM``; 130: ``SIGINT``; 1: falha pendente ou fonte fora do ar.
    """
    import logging

    from quantilica.cli.sdk import get_console

    console = get_console()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    if verbose:
        logging.getLogger("siconfi_fetcher").setLevel(logging.DEBUG)
    if not msc:
        console.print("[red]Erro:[/red] indique o que carregar: --msc")
        raise typer.Exit(2)
    if dias_de_reenvio < DIAS_DE_REENVIO_MINIMO and not aceitar_prazo_curto:
        console.print(
            f"[red]Erro:[/red] --dias-de-reenvio {dias_de_reenvio} é menor que "
            f"{DIAS_DE_REENVIO_MINIMO}: um prazo curto fecha grupos (ente, ano) com "
            "mês ainda não entregue, e o grupo fechado não reabre. Use "
            "--aceitar-prazo-curto se é isso mesmo que se quer."
        )
        raise typer.Exit(2)
    saida = output or fetcher.default_output
    try:
        prazo = prazo_de(ate=ate, max_minutos=max_minutos)
    except ValueError as exc:
        console.print(f"[red]Erro:[/red] {exc}")
        raise typer.Exit(2) from None
    parada = Parada(prazo)
    api = fetcher.api()
    codigos = set(ente or [])
    try:
        todos = entes_de(api.linhas("entes"))
        escopo_fase1(todos)  # recusa lista de entes truncada
        entes = ordem_do_backfill(todos)
        if codigos:
            faltam = codigos - {e.cod_ibge for e in entes}
            if faltam:
                console.print(f"[red]Erro:[/red] ente(s) fora da API: {sorted(faltam)}")
                raise typer.Exit(2)
            entes = [e for e in entes if e.cod_ibge in codigos]
    except FetchError as exc:
        console.print(f"[red]Erro:[/red] {exc}")
        raise typer.Exit(1) from None
    console.print(
        f"MSC: {len(entes)} ente(s); saída {saida}; prazo {prazo or 'nenhum'}; "
        f"dias de reenvio {dias_de_reenvio}"
    )
    codigo = 0
    resultado = ResultadoBackfill()
    with parada.instalar(ignorar_no_fim=True):
        try:
            try:
                resultado = executar_msc(
                    api,
                    saida,
                    entes,
                    parada=parada,
                    ano_inicio=ano_inicio,
                    ano_fim=ano_fim,
                    reiniciar=not resume,
                    producer=fetcher.name,
                    progresso=console.print,
                    workers=workers,
                    api_factory=fetcher.api_por_thread,
                    dias_de_reenvio=dias_de_reenvio,
                    intervalo_reconsulta_horas=intervalo_reconsulta_horas,
                )
            except FonteIndisponivel as exc:
                console.print(f"[red]Fonte indisponível:[/red] {exc}")
                resultado = exc.resultado or resultado
                codigo = 1
            parada.silenciar()  # o resumo sai inteiro, mesmo com outro sinal
        except Interrompido:  # o primeiro sinal caiu fora do trecho do executar_msc
            resultado.motivo_da_parada = "sinal"
        if resultado.motivo_da_parada == "sinal" and parada.sinal == signal.SIGINT:
            codigo = 130
        resumo = _resumo(resultado, saida)
        console.print_json(json.dumps(resumo))
        if resumo_json is not None:
            resumo_json.write_text(
                json.dumps(resumo, indent=1) + "\n", encoding="utf-8"
            )
    if codigo == 0 and not resultado.ok:
        codigo = 1
    if codigo:
        raise typer.Exit(codigo)


app = fetcher.app
