"""Universal Hive Parquet Lake converter for siconfi-fetcher.

Sete datasets, todos lidos do JSONL que a API devolveu (``<dataset>/<arquivo>@AAAAMMDD
.jsonl.gz``):

==================  ================  ==========================================
dataset             partições         um bruto vira
==================  ================  ==========================================
``entes``           (nenhuma)         ``entes.parquet`` (retrato vigente)
``extrato-entregas``  ``ano``         um Parquet por (ano, recorte de entes)
``dca``             ``ano``           um Parquet por (ano, recorte de entes)
``rreo``            ``ano``/``periodo``  um Parquet por (ano, bimestre, recorte)
``rgf``             ``ano``/``periodo``  um Parquet por (ano, quadrimestre, recorte)
``msc-movimento``   ``ano``/``mes``  um Parquet por (ente, ano, mês)
``msc-saldo-inicial``  ``ano``      um Parquet por (ente, ano)
==================  ================  ==========================================

``entes`` é um retrato sobrescrito inteiro, sem data no dado: fica sem ``ano=`` e o lake
guarda só o retrato vigente (as versões anteriores seguem no bruto).

Fidelidade à fonte: nenhuma chave do JSON é descartada nem renomeada. Os códigos e os
rótulos ficam como texto (os inteiros viram texto: ``cod_ibge``, ``cnpj``), os campos
numéricos da fonte (``valor``, ``populacao``, ``exercicio``, ``periodo``...) mantêm o
tipo. A única coluna que o lake não repete dentro do arquivo é a que coincide com uma
chave de partição (``periodo`` em RREO e RGF, ``mes_referencia`` não): ela vem do nome
da pasta.
"""

from __future__ import annotations

import gzip
import io
import logging
import re
from pathlib import Path
from typing import Any, cast

try:
    import polars as pl
    from quantilica.analytics.lake import ConvertResult, LakeWriter, output_id
    from quantilica.core.lake import (
        DatasetDescriptor,
        Planned,
        file_key,
        partition_types_for,
        select_current,
    )
except ImportError as exc:
    raise ImportError(
        "siconfi_fetcher.lake requer o extra 'analysis': "
        "uv add 'siconfi-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

from siconfi_fetcher import __version__

SOURCE_ID = "siconfi"
DATASETS = [
    "entes",
    "extrato-entregas",
    "dca",
    "rreo",
    "rgf",
    "msc-movimento",
    "msc-saldo-inicial",
]
PARTITION_KEYS: dict[str, tuple[str, ...]] = {
    "entes": (),
    "extrato-entregas": ("ano",),
    "dca": ("ano",),
    "rreo": ("ano", "periodo"),
    "rgf": ("ano", "periodo"),
    "msc-movimento": ("ano", "mes"),
    "msc-saldo-inicial": ("ano",),
}
MANIFEST_SUFFIX = ".manifest.json"

logger = logging.getLogger(__name__)

_ANO = re.compile(r"^[a-z0-9-]+?_(\d{4})(?:_|$)")
_PERIODO = re.compile(r"_(?:bim|quad)(\d)-")

INT_COLUMNS = (
    "exercicio",
    "populacao",
    "periodo",
    "classe_conta",
    "mes_referencia",
    "entrada_msc",
)
FLOAT_COLUMNS = ("valor",)
"""Colunas numéricas da fonte; as demais viram texto (códigos, rótulos, datas)."""


MSC_COLUNAS = (
    "tipo_matriz",
    "cod_ibge",
    "classe_conta",
    "conta_contabil",
    "poder_orgao",
    "ano_fonte_recursos",
    "fonte_recursos",
    "funcao",
    "subfuncao",
    "exercicio",
    "mes_referencia",
    "educacao_saude",
    "data_referencia",
    "entrada_msc",
    "natureza_despesa",
    "ano_inscricao",
    "natureza_receita",
    "valor",
    "natureza_conta",
    "tipo_valor",
    "complemento_fonte",
    "financeiro_permanente",
    "divida_consolidada",
)
COLUNAS_DECLARADAS: dict[str, tuple[str, ...]] = {
    "msc-movimento": MSC_COLUNAS,
    "msc-saldo-inicial": MSC_COLUNAS,
}
"""Colunas que todo arquivo do dataset tem no lake. A API de cada endpoint da MSC
devolve um conjunto de chaves (``financeiro_permanente`` e ``divida_consolidada`` só
vêm nas classes patrimoniais): um bruto sem esses dados ganha a coluna com nulos, para
que todos os Parquets tenham o mesmo esquema. Chave nova da fonte entra como coluna."""


def _tipos_declarados() -> dict[str, Any]:
    tipos: dict[str, Any] = dict.fromkeys(INT_COLUMNS, pl.Int64)
    tipos.update(dict.fromkeys(FLOAT_COLUMNS, pl.Float64))
    return tipos


def ano_do_nome(path: Path) -> int:
    """Ano do nome do bruto (``dca_2024_estados-capitais@...``)."""
    achado = _ANO.match(file_key(path))
    if achado is None:
        raise ValueError(f"sem ano no nome: {path.name}")
    return int(achado[1])


def periodo_do_nome(path: Path) -> str:
    """Período do nome do bruto (``rreo_2024_bim6-...``, ``rgf_2024_quad3-...``)."""
    achado = _PERIODO.search(file_key(path))
    if achado is None:
        raise ValueError(f"sem período no nome: {path.name}")
    return achado[1]


def particoes_do_nome(dataset: str, path: Path) -> dict[str, Any]:
    """Partições que o nome do bruto determina (``mes`` do MSC vem das linhas)."""
    chaves = PARTITION_KEYS[dataset]
    particoes: dict[str, Any] = {}
    if "ano" in chaves:
        particoes["ano"] = ano_do_nome(path)
    if "periodo" in chaves:
        particoes["periodo"] = periodo_do_nome(path)
    return particoes


def quadro(path: Path, dataset: str | None = None) -> pl.DataFrame:
    """O DataFrame de um bruto: tipos da fonte onde declarados, o resto como texto.

    Com ``dataset``, as colunas de :data:`COLUNAS_DECLARADAS` que o bruto não traz
    entram como texto nulo.

    Colunas só de nulo e inteiros fora da lista de números (códigos) viram texto, para
    que todo arquivo do dataset tenha o mesmo esquema.
    """
    aberto = gzip.open if path.name.endswith(".gz") else open
    with aberto(path, "rb") as fh:
        dados = fh.read()
    if not dados.strip():
        return pl.DataFrame()
    frame = pl.read_ndjson(io.BytesIO(dados), infer_schema_length=None)
    declarados = _tipos_declarados()
    casts = []
    for nome, tipo in frame.schema.items():
        if nome in declarados:
            casts.append(pl.col(nome).cast(declarados[nome]))
        elif tipo == pl.Null or tipo.is_integer():
            casts.append(pl.col(nome).cast(pl.Utf8))
    frame = frame.with_columns(casts) if casts else frame
    faltam = [
        pl.lit(None, dtype=pl.Utf8).alias(c)
        for c in COLUNAS_DECLARADAS.get(dataset or "", ())
        if c not in frame.columns
    ]
    return frame.with_columns(faltam) if faltam else frame


def _arquivos(input_dir: Path, dataset: str) -> list[Path]:
    """Brutos de ``dataset`` (sem manifestos e restos), todas as versões."""
    pasta = input_dir / dataset
    if not pasta.is_dir():
        return []
    return sorted(
        p
        for p in pasta.iterdir()
        if p.is_file()
        and p.name.endswith((".jsonl", ".jsonl.gz"))
        and not p.name.startswith(".")
    )


def _writer(lake_dir: Path, dataset: str, *, force: bool) -> LakeWriter:
    chaves = list(PARTITION_KEYS[dataset])
    return LakeWriter(
        lake_dir / SOURCE_ID / dataset,
        DatasetDescriptor(
            source_id=SOURCE_ID,
            dataset_id=dataset,
            alias=dataset.replace("-", "_"),
            partition_keys=chaves,
            partition_types=partition_types_for(chaves),
        ),
        force=force,
    )


class SiconfiLakeConverter:
    """Conversor do lake do SICONFI (entry point ``quantilica.lake``)."""

    source_id = SOURCE_ID

    def datasets(self) -> list[str]:
        """Dataset ids this converter writes to the lake."""
        return list(DATASETS)

    # -- convert ---------------------------------------------------------------

    def convert(
        self,
        input_dir: Path | str,
        lake_dir: Path | str,
        *,
        datasets: list[str] | None = None,
        force: bool = False,
    ) -> ConvertResult:
        """Converte a versão vigente de cada bruto para o lake.

        Args:
            input_dir: Raiz do acervo bruto (``<dataset>/<arquivo>@AAAAMMDD.jsonl.gz``).
            lake_dir: Raiz do lake.
            datasets: Datasets a converter (todos, se ``None``).
            force: Reconverte mesmo com o sha256 já registrado no lake.

        Returns:
            ConvertResult: Arquivos convertidos, pulados e erros.
        """
        raiz, lago = Path(input_dir), Path(lake_dir)
        resultado = ConvertResult()
        if not raiz.is_dir():
            resultado.errors.append(f"diretório '{raiz}' não existe")
            return resultado
        alvos = list(DATASETS)
        if datasets:
            resultado.errors.extend(
                f"dataset desconhecido: {d}" for d in datasets if d not in DATASETS
            )
            alvos = [d for d in DATASETS if d in datasets]
        for dataset in alvos:
            vigentes = cast("list[Path]", select_current(_arquivos(raiz, dataset)))
            if not vigentes:
                continue
            escritor = _writer(lago, dataset, force=force)
            for path in vigentes:
                try:
                    self._converter_um(escritor, dataset, path, resultado)
                except Exception as exc:  # noqa: BLE001 - um arquivo não derruba os demais
                    mensagem = str(exc).strip()
                    primeira = mensagem.splitlines()[0] if mensagem else repr(exc)
                    resultado.errors.append(f"{path.name}: {primeira}")
        return resultado

    def _converter_um(
        self, escritor: LakeWriter, dataset: str, path: Path, resultado: ConvertResult
    ) -> None:
        marca = f"siconfi-fetcher {__version__}"
        if dataset == "msc-movimento":
            self._converter_msc_movimento(escritor, path, marca, resultado)
            return
        particoes = particoes_do_nome(dataset, path)
        if escritor.is_current(path, partitions=particoes):
            resultado.skipped += 1
            return
        escrito = escritor.write_polars(
            quadro(path, dataset), path, partitions=particoes, converter=marca
        )
        if escrito.status == "skipped":
            resultado.skipped += 1
        else:
            resultado.converted += 1

    def _converter_msc_movimento(
        self, escritor: LakeWriter, path: Path, marca: str, resultado: ConvertResult
    ) -> None:
        """Um bruto por (ente, ano) vira um Parquet por mês (``ano=/mes=``)."""
        ano = ano_do_nome(path)
        if not escritor.force and escritor.origin_complete(path):
            resultado.skipped += 1
            return
        frame = quadro(path, "msc-movimento")
        if frame.is_empty():
            return
        meses = sorted(frame["mes_referencia"].unique().drop_nulls().to_list())
        chave = file_key(path)
        saidas = [output_id({"ano": ano, "mes": f"{m:02d}"}, chave) for m in meses]
        for mes in meses:
            fatia = frame.filter(pl.col("mes_referencia") == mes)
            escrito = escritor.write_polars(
                fatia,
                path,
                partitions={"ano": ano, "mes": f"{mes:02d}"},
                converter=marca,
                origin_outputs=saidas,
            )
            if escrito.status == "skipped":
                resultado.skipped += 1
            else:
                resultado.converted += 1

    # -- inventory -------------------------------------------------------------

    def inventory(self, input_dir: Path) -> list[Planned]:
        """Um ``Planned`` por arquivo bruto: o dataset que ele alimenta ou o motivo.

        Espelha :meth:`convert`: só a versão vigente de cada arquivo lógico (a de maior
        carimbo ``@``) vira Parquet; as anteriores são ``"superado"``. Arquivo fora das
        pastas dos datasets, ou que não é JSONL, vem como ``"nao_tabular"``; manifestos
        e restos ``*.tmp`` não entram.
        """
        raiz = Path(input_dir)
        if not raiz.is_dir():
            return []
        planejado: list[Planned] = []
        for dataset in DATASETS:
            arquivos = _arquivos(raiz, dataset)
            vigentes = set(cast("list[Path]", select_current(arquivos)))
            for path in arquivos:
                if path in vigentes:
                    planejado.append(Planned(path, dataset=dataset))
                else:
                    planejado.append(Planned(path, skip_reason="superado"))
        listados = {p.path for p in planejado}
        for path in sorted(raiz.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.name.endswith((MANIFEST_SUFFIX, ".tmp")) or path in listados:
                continue
            if ".backfill" in path.parts:
                continue
            planejado.append(Planned(path, skip_reason="nao_tabular"))
        return planejado


converter = SiconfiLakeConverter()
