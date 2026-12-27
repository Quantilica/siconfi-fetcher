"""Carga histórica da MSC com checkpoint por (ente, ano, mês, classe).

A MSC (Matriz de Saldos Contábeis) pede 8 consultas por (ente, mês) mais as de
saldo inicial de janeiro: ~872 por ente, ~4,9 milhões para os 5.598 entes, ao ritmo
de 1 requisição por segundo. A carga roda em fatias e tem de sobreviver a queda,
``kill`` e parada do serviço sem repetir nem duplicar linha.

**Unidade e checkpoint.** A unidade é ``ente:ano:mes:classe:tipo_valor``. Cada unidade
concluída vira **uma linha** num jornal por (ente, ano)
(``<saída>/.backfill/msc/<ente>_<ano>.jsonl``), gravada de uma vez e com ``fsync``: a
unidade existe se, e só se, a linha está completa. Uma morte no meio da gravação deixa
uma linha pela metade, que a retomada reconhece e corta (a unidade é refeita). Não há
estado em memória a perder.

**Consolidação.** Quando as unidades de um (ente, ano) estão todas concluídas, o jornal
vira os brutos ``msc-movimento_<ano>_<ente>`` e (com o saldo de janeiro)
``msc-saldo-inicial_<ano>_<ente>``, e o grupo entra no checkpoint geral
(``<saída>/.backfill/msc.json``, no formato do checkpoint do P5: ``completed`` e
``failed``; gravado em arquivo temporário, ``fsync`` e troca). O bruto só nasce de um
grupo completo, então não há bruto pela metade e a retomada não duplica linha: cada
unidade entra no bruto uma vez, qualquer que seja o número de interrupções.

**Mês recente vazio.** A API responde 200 com ``items`` vazio para mês que o ente ainda
não entregou. Unidade vazia de mês com menos de 90 dias não é definitiva: volta a ser
consultada nas execuções seguintes (a última linha do jornal para a unidade vale). Por
isso um ano só fecha o jornal (e entra no checkpoint) depois que o último mês dele
passou desses 90 dias (:func:`ano_encerrado`): o ano corrente nunca fecha, e o ano que
acabou de virar fica em aberto até lá (em janeiro, novembro e dezembro do ano anterior
ainda podem estar vazios e voltam a ser consultados). Os 90 dias são o parâmetro
``dias_de_reenvio`` (:data:`DIAS_DE_REENVIO`).

O vazio só é definitivo se foi consultado mais de ``dias_de_reenvio`` dias depois do fim
do mês: cada registro do jornal guarda o instante da consulta (chave ``d``), e uma
consulta feita cedo demais não encerra a unidade só porque o tempo passou. Registro sem
``d`` (jornal de versão anterior) vale como definitivo só em ano já encerrado. Uma
unidade vazia consultada há menos de ``intervalo_reconsulta_horas`` espera, e o grupo
em aberto só é consolidado de novo se trouxe linha nova.

**Parada limpa.** ``SIGTERM`` e ``SIGINT`` interrompem a consulta em andamento (a
unidade é refeita na retomada) e, se chegam durante a gravação de uma linha, esperam
ela terminar. Só o primeiro sinal interrompe; os seguintes (o systemd e o script de
coleta mandam ``SIGTERM`` duas vezes) apenas ficam registrados. ``--ate`` e
``--max-minutos`` limitam a fatia: a execução termina depois da unidade em curso.
"""

from __future__ import annotations

import calendar
import contextlib
import datetime as dt
import itertools
import json
import logging
import os
import queue
import signal
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType
from typing import Any

from quantilica.core.exceptions import FetchError

try:  # sem ``fcntl`` (Windows) a trava de execução única não existe
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]

from .bruto import gravar_versao, texto_da_linha
from .client import SiconfiApi
from .coleta import Ente, consulta_msc
from .constants import MSC_ANO_INICIO, MSC_CLASSES, SOURCE_ID
from .storage import DataRepository

logger = logging.getLogger(__name__)

__all__ = [
    "Checkpoint",
    "FonteIndisponivel",
    "Interrompido",
    "Jornal",
    "Parada",
    "ResultadoBackfill",
    "Unidade",
    "ano_encerrado",
    "executar_msc",
    "meses_fechados",
    "prazo_de",
    "unidade_final",
    "unidades_do_grupo",
]

DIAS_DE_REENVIO = 90
"""Mês vazio com menos que isto não é definitivo (a entrega pode atrasar).

Vale também para o ano: ele só encerra (jornal apagado, grupo no checkpoint) depois que
o fim de dezembro passou deste tanto de dias. É uma folga conservadora; o prazo
normativo de entrega da MSC mensal não está registrado neste repositório. É o padrão do
parâmetro ``dias_de_reenvio``."""
DIAS_DE_REENVIO_MINIMO = 60
"""Abaixo disto a CLI exige confirmação explícita: o grupo fechado não reabre."""
INTERVALO_RECONSULTA_HORAS = 24.0
"""Unidade vazia consultada há menos que isto não é consultada de novo (a próxima
passada, ou o reinício da unidade, não repete a mesma consulta no mesmo dia)."""
FALHAS_SEGUIDAS_MAXIMAS = 5
"""Grupos seguidos com falha de consulta: a fonte está fora, a execução para."""
MOVIMENTO = "period_change"
SALDO_INICIAL = "beginning_balance"
DATASET_MOVIMENTO = "msc-movimento"
DATASET_SALDO_INICIAL = "msc-saldo-inicial"


class Interrompido(BaseException):
    """Parada pedida por sinal. ``BaseException``: não é falha de unidade."""


class FonteIndisponivel(Exception):
    """Falhas seguidas demais: a API está fora do ar ou recusando.

    ``resultado`` traz o que a execução fez até parar.
    """

    resultado: ResultadoBackfill | None = None


@dataclass(frozen=True)
class Unidade:
    """Uma consulta da MSC: (ente, ano, mês, classe, tipo de valor)."""

    ente: int
    ano: int
    mes: int
    classe: int
    tipo_valor: str = MOVIMENTO

    @property
    def chave(self) -> str:
        """Id da unidade no jornal e no relatório."""
        return f"{self.ente}:{self.ano}:{self.mes}:{self.classe}:{self.tipo_valor}"


def meses_fechados(ano: int, hoje: dt.date) -> range:
    """Meses do ``ano`` já encerrados em ``hoje`` (no ano corrente, até o anterior)."""
    if ano < hoje.year:
        return range(1, 13)
    if ano == hoje.year:
        return range(1, hoje.month)
    return range(1, 1)


def unidades_do_grupo(ente: int, ano: int, hoje: dt.date) -> list[Unidade]:
    """Todas as unidades de um (ente, ano), em ordem de mês e de classe.

    Movimento (``period_change``) de cada mês fechado e, em janeiro, o saldo
    inicial (``beginning_balance``).
    """
    unidades: list[Unidade] = []
    for mes in meses_fechados(ano, hoje):
        for classe in MSC_CLASSES:
            unidades.append(Unidade(ente, ano, mes, classe, MOVIMENTO))
            if mes == 1:
                unidades.append(Unidade(ente, ano, mes, classe, SALDO_INICIAL))
    return unidades


def _fim_do_mes(ano: int, mes: int) -> dt.date:
    return dt.date(ano, mes, calendar.monthrange(ano, mes)[1])


def unidade_final(
    unidade: Unidade,
    linhas: int,
    hoje: dt.date,
    dias_de_reenvio: int = DIAS_DE_REENVIO,
    consultada: dt.datetime | None = None,
) -> bool:
    """A unidade não precisa voltar a ser consultada.

    Tem linhas, ou está vazia e foi consultada mais de ``dias_de_reenvio`` dias depois
    do fim do mês (vazio de verdade: o ente não enviou). ``consultada`` é o instante
    da última consulta, do jornal; sem ele (registro de versão anterior) o vazio só é
    definitivo em ano já encerrado (:func:`ano_encerrado`).
    """
    if linhas > 0:
        return True
    if consultada is None:
        return ano_encerrado(unidade.ano, hoje, dias_de_reenvio)
    fim = _fim_do_mes(unidade.ano, unidade.mes)
    return (consultada.date() - fim).days > dias_de_reenvio


def ano_encerrado(
    ano: int, hoje: dt.date, dias_de_reenvio: int = DIAS_DE_REENVIO
) -> bool:
    """O ano pode fechar: o último mês dele passou do prazo de entrega e reenvio.

    É a mesma regra de :func:`unidade_final` aplicada a dezembro, o mês que vence por
    último. O ano que acabou de virar ainda não está encerrado: seus últimos meses
    podem não ter sido entregues.
    """
    return (hoje - _fim_do_mes(ano, 12)).days > dias_de_reenvio


def _instante(valor: Any) -> dt.datetime | None:
    """Lê o ``d`` de um registro do jornal (ISO 8601; sem fuso vale UTC)."""
    if not isinstance(valor, str):
        return None
    try:
        instante = dt.datetime.fromisoformat(valor)
    except ValueError:
        return None
    return instante if instante.tzinfo else instante.replace(tzinfo=dt.UTC)


def _consultada_ha_pouco(
    quando: dt.datetime | None, agora: dt.datetime, horas: float
) -> bool:
    """A unidade foi consultada há menos de ``horas`` horas."""
    return quando is not None and agora - quando < dt.timedelta(hours=horas)


class Jornal:
    """Jornal das unidades concluídas de um (ente, ano): uma linha JSON por unidade."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _registros(
        self,
    ) -> Iterator[tuple[str, list[dict[str, Any]], dt.datetime | None, int]]:
        """``(chave, linhas, consulta, fim do registro)`` até o primeiro inválido.

        ``consulta`` é o instante gravado em ``d`` (``None`` em registro antigo ou com
        ``d`` ilegível: a chave extra é ignorada por quem não a conhece).
        """
        if not self.path.is_file():
            return
        with open(self.path, "rb") as fh:
            while True:
                bruto = fh.readline()
                if not bruto:
                    return
                if not bruto.endswith(b"\n"):
                    return  # linha pela metade: a gravação foi interrompida
                try:
                    registro = json.loads(bruto)
                    chave, rows = registro["u"], registro["rows"]
                    if not isinstance(chave, str) or not isinstance(rows, list):
                        raise ValueError("registro fora do formato")
                except (ValueError, KeyError, TypeError):
                    return
                yield chave, rows, _instante(registro.get("d")), fh.tell()

    def reparar(self) -> int:
        """Corta o que sobra depois do último registro completo; devolve os bytes."""
        if not self.path.is_file():
            return 0
        fim = 0
        for _chave, _rows, _d, fim_do_registro in self._registros():
            fim = fim_do_registro
        sobra = self.path.stat().st_size - fim
        if sobra:
            with open(self.path, "r+b") as fh:
                fh.truncate(fim)
                fh.flush()
                os.fsync(fh.fileno())
            logger.warning(
                "%s: cortados %d bytes de registro incompleto", self.path.name, sobra
            )
        return sobra

    def concluidas(self) -> dict[str, int]:
        """``chave -> linhas`` das unidades concluídas (a última gravação vale)."""
        return {chave: len(rows) for chave, rows, _d, _ in self._registros()}

    def consultas(self) -> dict[str, dt.datetime | None]:
        """``chave -> instante da última consulta`` (``None`` em registro antigo)."""
        return {chave: d for chave, _rows, d, _ in self._registros()}

    def textos(self) -> dict[str, list[str]]:
        """``chave -> linhas em texto JSON`` (a última gravação de cada unidade vale).

        Cada registro é lido, convertido em texto e solto: na memória fica só o texto
        das linhas (uma ordem de grandeza menos que os objetos de uma carga grande).
        """
        saida: dict[str, list[str]] = {}
        for chave, rows, _d, _ in self._registros():
            saida[chave] = [texto_da_linha(r) for r in rows]
        return saida

    def acrescentar(
        self,
        chave: str,
        rows: list[dict[str, Any]],
        consultada: dt.datetime | None = None,
    ) -> int:
        """Grava a unidade de uma vez, com ``fsync``; devolve os bytes.

        ``consultada`` vai na chave ``d`` (ISO 8601 em UTC): o leitor da versão anterior
        ignora chaves que não conhece.
        """
        registro: dict[str, Any] = {"u": chave, "rows": rows}
        if consultada is not None:
            registro["d"] = consultada.astimezone(dt.UTC).isoformat()
        texto = json.dumps(registro, ensure_ascii=False, separators=(",", ":"))
        dados = (texto + "\n").encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, dados)
            os.fsync(fd)
        finally:
            os.close(fd)
        return len(dados)

    @property
    def marca(self) -> Path:
        """Arquivo ao lado do jornal com o total de linhas da última consolidação."""
        return self.path.with_suffix(".consolidado")

    def consolidado_com(self) -> int | None:
        """Total de linhas do jornal quando o bruto foi gravado pela última vez."""
        try:
            return int(self.marca.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def marcar_consolidado(self, linhas: int) -> None:
        """Anota que o bruto já reflete ``linhas`` linhas do jornal."""
        self.marca.write_text(str(linhas), encoding="utf-8")

    def remover(self) -> None:
        """Apaga o jornal (o bruto já tem as linhas)."""
        self.path.unlink(missing_ok=True)
        self.marca.unlink(missing_ok=True)


class Checkpoint:
    """Checkpoint dos grupos concluídos, no formato do checkpoint do P5."""

    def __init__(self, path: Path, name: str = "msc") -> None:
        self.path = path
        self.name = name
        self.completed: set[str] = set()
        self.failed: dict[str, str] = {}

    def carregar(self) -> None:
        """Lê o arquivo, se existir (ilegível é erro: não se recomeça às cegas)."""
        if not self.path.is_file():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.completed = set(data.get("completed", []))
        self.failed = dict(data.get("failed", {}))

    def salvar(self, agora: dt.datetime | None = None) -> None:
        """Grava em arquivo temporário, com ``fsync``, e troca (atômico)."""
        agora = agora or dt.datetime.now(dt.UTC)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        payload = {
            "name": self.name,
            "updated_at": agora.isoformat(),
            "completed": sorted(self.completed),
            "failed": self.failed,
        }
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.path)
        fd = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def prazo_de(
    *,
    ate: str | None = None,
    max_minutos: float | None = None,
    agora: dt.datetime | None = None,
) -> dt.datetime | None:
    """Instante em que a fatia acaba: o mais cedo entre ``--ate`` e ``--max-minutos``.

    ``ate`` é ``HH:MM`` no horário local, a próxima ocorrência depois de ``agora``.
    """
    agora = agora or dt.datetime.now().astimezone()
    candidatos: list[dt.datetime] = []
    if ate:
        try:
            hora = dt.datetime.strptime(ate, "%H:%M").time()
        except ValueError as exc:
            raise ValueError(f"--ate espera HH:MM, recebi {ate!r}") from exc
        alvo = agora.replace(
            hour=hora.hour, minute=hora.minute, second=0, microsecond=0
        )
        if alvo <= agora:
            alvo += dt.timedelta(days=1)
        candidatos.append(alvo)
    if max_minutos is not None:
        if max_minutos <= 0:
            raise ValueError("--max-minutos deve ser positivo")
        candidatos.append(agora + dt.timedelta(minutes=max_minutos))
    return min(candidatos) if candidatos else None


class Parada:
    """Pedido de parada: sinal (``SIGTERM``/``SIGINT``) e prazo da fatia.

    O primeiro sinal interrompe a consulta em andamento (levanta :class:`Interrompido`),
    exceto dentro de :meth:`protegido`, onde só marca o pedido: a gravação termina e a
    parada vale na unidade seguinte. Os sinais seguintes só marcam. O tratador não
    adquire lock (um sinal que reentra nele esperaria o lock que ele mesmo segura).
    """

    def __init__(
        self,
        prazo: dt.datetime | None = None,
        *,
        relogio: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self.prazo = prazo
        self._relogio = relogio or (lambda: dt.datetime.now().astimezone())
        self._pedido = False
        self.sinal: int | None = None
        self._protegido = 0
        self._ordem = itertools.count()
        self._antigos: dict[int, Any] = {}

    def pedir(self, sinal: int | None = None) -> None:
        """Marca o pedido de parada (``sinal`` só vale se ainda não houver um)."""
        if sinal is not None and self.sinal is None:
            self.sinal = sinal
        self._pedido = True

    def _tratar(self, signum: int, _frame: FrameType | None) -> None:
        # next() de itertools.count é uma só chamada em C: o sinal que reentra aqui
        # recebe o número seguinte, então só uma chamada vê 0 e pode levantar
        primeiro = next(self._ordem) == 0
        self.pedir(signum if primeiro else None)
        if primeiro and not self._protegido:
            raise Interrompido(signal.Signals(signum).name)

    @contextlib.contextmanager
    def instalar(self, *, ignorar_no_fim: bool = False) -> Iterator[Parada]:
        """Instala o tratador de ``SIGTERM`` e ``SIGINT`` (só no thread principal).

        ``ignorar_no_fim`` os ignora na saída, em vez de restaurar o padrão: o processo
        acaba logo depois e, na finalização do Python, um sinal tardio mataria o
        processo (código -15) com o trabalho já salvo.
        """
        if threading.current_thread() is not threading.main_thread():
            yield self
            return
        for signum in (signal.SIGTERM, signal.SIGINT):
            self._antigos[signum] = signal.signal(signum, self._tratar)
        try:
            yield self
        finally:
            for signum, antigo in self._antigos.items():
                signal.signal(signum, signal.SIG_IGN if ignorar_no_fim else antigo)
            self._antigos.clear()

    @contextlib.contextmanager
    def protegido(self) -> Iterator[None]:
        """Região em que o sinal só marca o pedido."""
        self._protegido += 1
        try:
            yield
        finally:
            self._protegido -= 1

    def silenciar(self) -> None:
        """Daqui em diante nenhum sinal levanta: só marca (fim da execução)."""
        self._protegido += 1

    @property
    def motivo(self) -> str | None:
        """``sinal``, ``prazo`` ou ``None`` se pode seguir."""
        if self._pedido:
            return "sinal"
        if self.prazo is not None and self._relogio() >= self.prazo:
            return "prazo"
        return None


@dataclass
class ResultadoBackfill:
    """O que uma execução fez."""

    motivo_da_parada: str = "concluido"
    unidades: int = 0
    unidades_ja_feitas: int = 0
    grupos_concluidos: int = 0
    grupos_abertos: int = 0
    grupos_pendentes: int = 0
    falhas: dict[str, str] = field(default_factory=dict)
    linhas: int = 0
    bytes_jornal: int = 0
    bytes_bruto: int = 0
    brutos: list[Path] = field(default_factory=list)
    segundos: float = 0.0

    @property
    def ok(self) -> bool:
        """Sem falha pendente."""
        return not self.falhas


def _pendentes(
    unidades: Sequence[Unidade],
    feitas: dict[str, int],
    consultas: dict[str, dt.datetime | None],
    hoje: dt.date,
    dias_de_reenvio: int,
    agora: dt.datetime,
    intervalo_horas: float,
) -> list[Unidade]:
    """Unidades a consultar: as que faltam e as vazias nem finais nem recentes."""
    saida: list[Unidade] = []
    for u in unidades:
        quando = consultas.get(u.chave)
        if u.chave in feitas and (
            unidade_final(u, feitas[u.chave], hoje, dias_de_reenvio, quando)
            or _consultada_ha_pouco(quando, agora, intervalo_horas)
        ):
            continue
        saida.append(u)
    return saida


def _encerra(
    ano: int,
    unidades: Sequence[Unidade],
    feitas: dict[str, int],
    consultas: dict[str, dt.datetime | None],
    hoje: dt.date,
    dias_de_reenvio: int,
) -> bool:
    """O grupo fecha: o ano está encerrado e nenhuma unidade pode voltar a mudar."""
    return ano_encerrado(ano, hoje, dias_de_reenvio) and all(
        u.chave in feitas
        and unidade_final(
            u, feitas[u.chave], hoje, dias_de_reenvio, consultas.get(u.chave)
        )
        for u in unidades
    )


def _concluir(
    grupo: str,
    jornal: Jornal,
    unidades: Sequence[Unidade],
    feitas: dict[str, int],
    consultas: dict[str, dt.datetime | None],
    *,
    ente: int,
    ano: int,
    saida: Path,
    hoje: dt.date,
    dias_de_reenvio: int,
    checkpoint: Checkpoint,
    resultado: ResultadoBackfill,
    parada: Parada,
    producer: str,
    url_base: str,
    agora_fn: Callable[[], dt.datetime],
) -> bool:
    """Fecha o grupo (ano encerrado) ou o mantém em aberto; ``True`` se gravou o bruto.

    O grupo em aberto só é consolidado de novo se o total de linhas do jornal mudou
    desde a última consolidação (a marca ao lado do jornal).
    """
    encerra = _encerra(ano, unidades, feitas, consultas, hoje, dias_de_reenvio)
    total = sum(feitas.values())
    if not encerra and jornal.consolidado_com() == total:
        resultado.grupos_abertos += 1
        if checkpoint.failed.pop(grupo, None) is not None:
            checkpoint.salvar(agora_fn())
        resultado.falhas.pop(grupo, None)
        return False
    with parada.protegido():
        _consolidar(
            jornal,
            ente,
            ano,
            saida,
            hoje,
            producer=producer,
            resultado=resultado,
            url_base=url_base,
            agora=agora_fn(),
            dias_de_reenvio=dias_de_reenvio,
        )
        checkpoint.failed.pop(grupo, None)
        resultado.falhas.pop(grupo, None)
        if encerra:
            checkpoint.completed.add(grupo)
            jornal.remover()
            resultado.grupos_concluidos += 1
        else:
            jornal.marcar_consolidado(total)
            resultado.grupos_abertos += 1
        checkpoint.salvar(agora_fn())
    return True


def _dir_jornal(saida: Path) -> Path:
    return saida / ".backfill" / "msc"


@contextlib.contextmanager
def trava(saida: Path) -> Iterator[None]:
    """Uma execução de cada vez por diretório de saída (``flock``)."""
    pasta = saida / ".backfill"
    pasta.mkdir(parents=True, exist_ok=True)
    if fcntl is None:  # pragma: no cover
        yield
        return
    with open(pasta / "msc.lock", "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise FetchError(
                f"outro `backfill --msc` já usa {saida} (trava {pasta / 'msc.lock'})"
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _consolidar(
    jornal: Jornal,
    ente: int,
    ano: int,
    saida: Path,
    hoje: dt.date,
    *,
    producer: str,
    resultado: ResultadoBackfill,
    url_base: str,
    agora: dt.datetime,
    dias_de_reenvio: int = DIAS_DE_REENVIO,
) -> None:
    """Grava os brutos de um (ente, ano) a partir do jornal (uma versão por dataset)."""
    por_dataset: dict[str, list[str]] = {
        DATASET_MOVIMENTO: [],
        DATASET_SALDO_INICIAL: [],
    }
    registros = jornal.textos()
    for chave in list(registros):
        tipo = chave.rsplit(":", 1)[1]
        alvo = DATASET_MOVIMENTO if tipo == MOVIMENTO else DATASET_SALDO_INICIAL
        por_dataset[alvo].extend(registros.pop(chave))
    repo = DataRepository(saida)
    for dataset in list(por_dataset):
        rows = por_dataset.pop(dataset)
        if not rows:
            continue
        destino = repo.path_for_entry(
            {"group": dataset, "base_id": dataset, "year": ano, "slug": str(ente)},
            last_modified=hoje,
        )
        gravado = gravar_versao(
            destino,
            rows,
            dataset_id=dataset,
            url=f"{url_base}/msc_*?id_ente={ente}&an_referencia={ano}",
            source_id=SOURCE_ID,
            producer=producer,
            metadata={
                "ente": ente,
                "ano": ano,
                "origem": "backfill-msc",
                "dias_de_reenvio": dias_de_reenvio,
            },
            agora=agora,
        )
        if gravado.status != "unchanged":
            resultado.bytes_bruto += gravado.path.stat().st_size
            resultado.brutos.append(gravado.path)


def _consultar_unidade(api: SiconfiApi, unidade: Unidade) -> list[dict[str, Any]]:
    consulta = consulta_msc(
        unidade.ente, unidade.ano, unidade.mes, unidade.classe, unidade.tipo_valor
    )
    return api.linhas(consulta.endpoint, consulta.params)


Resposta = tuple[Unidade, "list[dict[str, Any]] | Exception"]


def _resultados(
    api: SiconfiApi,
    api_factory: Callable[[], SiconfiApi],
    pendentes: Sequence[Unidade],
    workers: int,
    parada: Parada,
) -> Iterator[Resposta]:
    """Consulta as ``pendentes`` e entrega cada resultado ao thread principal.

    Com ``workers > 1`` as consultas correm em threads (cada um com o seu cliente;
    o ritmo de 1 requisição por segundo vem da política do host, que os clientes
    compartilham), o que cobre a latência de 2 a 105 s por chamada. Só o thread
    principal escreve no jornal. Uma falha ou um pedido de parada (prazo) faz os
    threads não puxarem mais nada; o que já estava em voo termina e é entregue.
    """
    if workers <= 1:
        for unidade in pendentes:
            if parada.motivo:
                return
            try:
                rows = _consultar_unidade(api, unidade)
            except Exception as exc:
                yield unidade, exc
                return
            yield unidade, rows
        return

    tarefas: queue.Queue[Unidade] = queue.Queue()
    for unidade in pendentes:
        tarefas.put(unidade)
    respostas: queue.Queue[Resposta] = queue.Queue()
    cancelar = threading.Event()

    def trabalhar() -> None:
        cliente = api_factory()
        while not cancelar.is_set():
            try:
                unidade = tarefas.get_nowait()
            except queue.Empty:
                return
            try:
                rows = _consultar_unidade(cliente, unidade)
            except Exception as exc:
                cancelar.set()
                respostas.put((unidade, exc))
                return
            respostas.put((unidade, rows))

    threads = [
        threading.Thread(target=trabalhar, daemon=True, name=f"msc-{i}")
        for i in range(min(workers, len(pendentes)))
    ]
    for t in threads:
        t.start()
    try:
        while True:
            try:
                resposta = respostas.get(timeout=0.2)
            except queue.Empty:
                if parada.motivo:
                    cancelar.set()
                if not any(t.is_alive() for t in threads) and respostas.empty():
                    return
            else:
                yield resposta
                if (
                    parada.motivo
                ):  # sinal dentro de protegido(): vale na unidade seguinte
                    cancelar.set()
    finally:
        cancelar.set()


def executar_msc(
    api: SiconfiApi,
    saida: Path,
    entes: Sequence[Ente],
    *,
    parada: Parada,
    hoje: dt.date | None = None,
    ano_inicio: int = MSC_ANO_INICIO,
    ano_fim: int | None = None,
    reiniciar: bool = False,
    producer: str = SOURCE_ID,
    relogio: Callable[[], dt.datetime] | None = None,
    progresso: Callable[[str], None] | None = None,
    workers: int = 1,
    api_factory: Callable[[], SiconfiApi] | None = None,
    dias_de_reenvio: int = DIAS_DE_REENVIO,
    intervalo_reconsulta_horas: float = INTERVALO_RECONSULTA_HORAS,
) -> ResultadoBackfill:
    """Roda a carga da MSC dos ``entes`` (já na ordem desejada) até acabar ou parar.

    ``workers`` consultas em paralelo (``api_factory`` dá um cliente por thread; sem
    ela, todos usam ``api``).

    ``dias_de_reenvio``: depois do fim de um mês, o vazio é "ainda não entregue" por
    este tanto de dias, e o ano só fecha depois que dezembro passou dele. ``hoje`` é o
    relógio (``relogio`` dá o instante gravado em cada consulta e conta o intervalo
    de reconsulta; ambos são injetáveis nos testes).

    ``intervalo_reconsulta_horas``: unidade vazia consultada há menos que isto espera.
    O grupo ainda em aberto só é consolidado de novo se ganhou linha.

    Retoma do checkpoint (``reiniciar`` o ignora e apaga os jornais). Não duplica
    linha: ver o texto do módulo.

    Raises:
        FonteIndisponivel: :data:`FALHAS_SEGUIDAS_MAXIMAS` grupos seguidos falharam.

    Um sinal durante uma consulta termina a execução com ``motivo_da_parada ==
    "sinal"`` (o estado já está salvo); ``parada.sinal`` diz qual foi.
    """
    hoje = hoje or dt.date.today()
    ano_fim = ano_fim or hoje.year
    agora_fn = relogio or (lambda: dt.datetime.now(dt.UTC))
    resultado = ResultadoBackfill()
    inicio = time.monotonic()
    aviso = progresso or (lambda _t: None)

    with trava(saida):
        pasta_jornais = _dir_jornal(saida)
        checkpoint = Checkpoint(saida / ".backfill" / "msc.json")
        falhas_seguidas = 0
        try:
            if reiniciar:
                for antigo in (
                    *pasta_jornais.glob("*.jsonl"),
                    *pasta_jornais.glob("*.consolidado"),
                ):
                    antigo.unlink()
                checkpoint.salvar(agora_fn())
            else:
                checkpoint.carregar()
            for ente in entes:
                for ano in range(ano_inicio, ano_fim + 1):
                    unidades = unidades_do_grupo(ente.cod_ibge, ano, hoje)
                    if not unidades:
                        continue
                    grupo = f"{ente.cod_ibge}:{ano}"
                    if grupo in checkpoint.completed:
                        continue
                    if parada.motivo:
                        resultado.motivo_da_parada = parada.motivo
                        return resultado
                    jornal = Jornal(pasta_jornais / f"{ente.cod_ibge}_{ano}.jsonl")
                    jornal.reparar()
                    feitas = jornal.concluidas()
                    consultas = jornal.consultas()
                    pendentes = _pendentes(
                        unidades,
                        feitas,
                        consultas,
                        hoje,
                        dias_de_reenvio,
                        agora_fn(),
                        intervalo_reconsulta_horas,
                    )
                    resultado.unidades_ja_feitas += len(unidades) - len(pendentes)
                    falhou = False
                    sucessos = 0
                    fabrica = api_factory or (lambda: api)
                    for unidade, resposta in _resultados(
                        api, fabrica, pendentes, workers, parada
                    ):
                        if isinstance(resposta, Exception):
                            if not falhou:
                                checkpoint.failed[grupo] = (
                                    f"{unidade.chave}: {resposta}"
                                )
                                resultado.falhas[grupo] = checkpoint.failed[grupo]
                                logger.error(
                                    "MSC %s falhou: %s", unidade.chave, resposta
                                )
                            falhou = True
                            continue
                        consulta = agora_fn()
                        with parada.protegido():
                            resultado.bytes_jornal += jornal.acrescentar(
                                unidade.chave, resposta, consulta
                            )
                        feitas[unidade.chave] = len(resposta)
                        consultas[unidade.chave] = consulta
                        sucessos += 1
                        resultado.unidades += 1
                        resultado.linhas += len(resposta)
                        logger.debug("MSC %s: %d linhas", unidade.chave, len(resposta))
                    if not falhou and sucessos < len(pendentes):
                        resultado.motivo_da_parada = parada.motivo or "sinal"
                        resultado.grupos_pendentes += 1
                        return resultado
                    if falhou:
                        checkpoint.salvar(agora_fn())
                        falhas_seguidas += 1
                        if falhas_seguidas >= FALHAS_SEGUIDAS_MAXIMAS:
                            resultado.motivo_da_parada = "falhas"
                            erro = FonteIndisponivel(
                                f"{falhas_seguidas} grupos seguidos com falha; "
                                f"último: {checkpoint.failed[grupo]}"
                            )
                            erro.resultado = resultado
                            raise erro
                        continue
                    falhas_seguidas = 0
                    if _concluir(
                        grupo,
                        jornal,
                        unidades,
                        feitas,
                        consultas,
                        ente=ente.cod_ibge,
                        ano=ano,
                        saida=saida,
                        hoje=hoje,
                        dias_de_reenvio=dias_de_reenvio,
                        checkpoint=checkpoint,
                        resultado=resultado,
                        parada=parada,
                        producer=producer,
                        url_base=api.base_url,
                        agora_fn=agora_fn,
                    ):
                        aviso(f"{grupo} ({ente.nome}) concluído")
        except Interrompido:
            # sinal durante uma consulta: o jornal e o checkpoint já estão em dia
            resultado.motivo_da_parada = "sinal"
        finally:
            resultado.segundos = time.monotonic() - inicio
    return resultado
