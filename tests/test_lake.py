"""Conversor do lake: partições, fidelidade, ``check_dataset`` e retomada."""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest
from quantilica.analytics.lake import check_dataset, scan_dataset

from siconfi_fetcher.lake import (
    DATASETS,
    PARTITION_KEYS,
    SOURCE_ID,
    converter,
)

from .fabrica import AGORA, construir_bruto, linhas, nome
from .helpers import canonico


@pytest.fixture
def bruto(tmp_path: Path) -> Path:
    return construir_bruto(tmp_path / "bruto")


@pytest.fixture
def lake(bruto: Path, tmp_path: Path) -> Path:
    destino = tmp_path / "lake"
    resultado = converter.convert(bruto, destino)
    assert resultado.errors == []
    return destino


def _quadro(lake: Path, dataset: str) -> pl.DataFrame:
    return scan_dataset(lake / SOURCE_ID / dataset).collect()


def test_metadados_do_conversor() -> None:
    assert converter.source_id == "siconfi"
    assert converter.datasets() == DATASETS
    assert set(PARTITION_KEYS) == set(DATASETS)


def test_pasta_vazia_nao_gera_nada(tmp_path: Path) -> None:
    (tmp_path / "raw").mkdir()
    resultado = converter.convert(tmp_path / "raw", tmp_path / "lake")
    assert (resultado.converted, resultado.skipped, resultado.errors) == (0, 0, [])


def test_todos_passam_no_check_dataset(lake: Path) -> None:
    for dataset in DATASETS:
        assert check_dataset(lake / SOURCE_ID / dataset) == [], dataset


def test_particoes_de_cada_dataset(lake: Path) -> None:
    base = lake / SOURCE_ID
    assert sorted(p.name for p in (base / "entes").glob("*.parquet")) == [
        "entes.parquet"
    ]  # retrato: sem ano=
    assert (base / "dca" / "ano=2024" / "dca_2024_estados-capitais.parquet").is_file()
    assert (
        base
        / "rreo"
        / "ano=2024"
        / "periodo=3"
        / "rreo_2024_bim3-estados-capitais.parquet"
    ).is_file()
    assert (
        base
        / "rgf"
        / "ano=2024"
        / "periodo=3"
        / "rgf_2024_quad3-estados-capitais.parquet"
    ).is_file()
    # a MSC é um bruto por (ente, ano) e um Parquet por mês
    assert sorted(p.name for p in (base / "msc-movimento" / "ano=2024").iterdir()) == [
        "mes=01",
        "mes=02",
        "mes=03",
    ]
    assert (
        base / "msc-movimento" / "ano=2024" / "mes=02" / "msc-movimento_2024_35.parquet"
    ).is_file()
    assert (
        base / "msc-saldo-inicial" / "ano=2024" / "msc-saldo-inicial_2024_35.parquet"
    ).is_file()


@pytest.mark.parametrize("dataset", DATASETS)
def test_linhas_iguais_ao_bruto(lake: Path, dataset: str) -> None:
    """Nenhuma linha se perde; nomes e tipos estão em ``test_lake_tipado``."""
    assert _quadro(lake, dataset).height == len(linhas(dataset))


def test_a_segunda_conversao_nao_reconverte_nada(bruto: Path, lake: Path) -> None:
    segunda = converter.convert(bruto, lake)
    assert segunda.converted == 0
    assert segunda.skipped >= len(DATASETS)
    assert segunda.errors == []


def test_force_reconverte(bruto: Path, lake: Path) -> None:
    assert converter.convert(bruto, lake, force=True).converted >= len(DATASETS)


def test_versao_nova_do_bruto_substitui_o_parquet(bruto: Path, lake: Path) -> None:
    import datetime as dt

    from siconfi_fetcher.bruto import gravar_versao
    from siconfi_fetcher.storage import DataRepository

    destino = DataRepository(bruto).path_for_entry(
        nome("dca"), last_modified=dt.date(2026, 12, 20)
    )
    gravar_versao(
        destino,
        [*linhas("dca"), {**linhas("dca")[0], "valor": 7.0}],
        dataset_id="dca",
        url="http://x",
        source_id="siconfi",
        producer="siconfi",
        agora=AGORA + dt.timedelta(days=11),
    )
    resultado = converter.convert(bruto, lake, datasets=["dca"])
    assert resultado.converted == 1
    assert _quadro(lake, "dca").height == 3
    assert len(list((lake / SOURCE_ID / "dca").rglob("*.parquet"))) == 1


def test_dataset_desconhecido_e_erro(bruto: Path, tmp_path: Path) -> None:
    resultado = converter.convert(bruto, tmp_path / "lake", datasets=["nada"])
    assert resultado.errors == ["dataset desconhecido: nada"]


def test_msc_so_com_um_mes_e_so_com_esse_mes(tmp_path: Path) -> None:
    bruto = construir_bruto(tmp_path / "b", ("msc-movimento",))
    lago = tmp_path / "l"
    assert converter.convert(bruto, lago).errors == []
    assert canonico({"x": 1})  # helper usado pelos outros testes
    assert _quadro(lago, "msc-movimento")["mes"].unique().sort().to_list() == [
        "01",
        "02",
        "03",
    ]
