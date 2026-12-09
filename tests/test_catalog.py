"""Catálogo: um grupo por dataset, o baixável marcado e os nomes de arquivo."""

from __future__ import annotations

import datetime as dt

import pytest

from siconfi_fetcher.catalog import GROUP_ALIASES, GROUPS, PADRAO, list_datasets

HOJE = dt.date(2026, 12, 9)


def test_um_grupo_por_dataset() -> None:
    assert list(GROUPS) == [
        "entes",
        "extrato-entregas",
        "dca",
        "rreo",
        "rgf",
        "msc-movimento",
        "msc-saldo-inicial",
    ]
    assert (
        set(GROUP_ALIASES["padrao"])
        == set(PADRAO)
        == {"entes", "extrato-entregas", "dca", "rreo", "rgf"}
    )


def test_apelidos_e_grupos_listam_e_o_desconhecido_falha() -> None:
    for chave in (*GROUPS, *GROUP_ALIASES):
        assert list_datasets(chave, hoje=HOJE)
    with pytest.raises(ValueError, match="Grupo desconhecido"):
        list_datasets("grupo_inexistente_xyz")


def test_ids_sao_unicos_e_a_msc_nao_baixa() -> None:
    entradas = list_datasets(hoje=HOJE)
    ids = [e["id"] for e in entradas]
    assert len(ids) == len(set(ids))
    msc = [e for e in entradas if e["group"].startswith("msc-")]
    assert msc and all(e["download"] is False for e in msc)
    assert all("backfill --msc" in e["download_note"] for e in msc)
    assert all(e["download"] for e in entradas if not e["group"].startswith("msc-"))


def test_anos_e_periodos() -> None:
    rreo = list_datasets("rreo", hoje=HOJE)
    assert {e["year"] for e in rreo} == set(range(2015, 2027))
    por_ano = {a: [e["periodo"] for e in rreo if e["year"] == a] for a in (2015, 2026)}
    assert por_ano[2015] == [1, 2, 3, 4, 5, 6]
    assert por_ano[2026] == [1, 2, 3, 4, 5]  # o 6º bimestre de 2026 ainda não fechou
    rgf = list_datasets("rgf", hoje=HOJE)
    assert [e["periodo"] for e in rgf if e["year"] == 2026] == [1, 2]  # 3º ainda não
    assert {e["year"] for e in list_datasets("dca", hoje=HOJE)} == set(
        range(2013, 2027)
    )
    assert [e["id"] for e in list_datasets("entes", hoje=HOJE)] == ["entes"]


def test_ids_com_recorte_e_periodo() -> None:
    ids = {e["id"] for e in list_datasets("padrao", hoje=HOJE)}
    assert "dca_2024_estados-capitais" in ids
    assert "rreo_2024_bim6-estados-capitais" in ids
    assert "rgf_2024_quad3-estados-capitais" in ids
    assert "extrato-entregas_2013_estados-capitais" in ids


def test_a_entrada_do_ano_corrente_e_marcada_como_a_publicar() -> None:
    corrente = [e for e in list_datasets("dca", hoje=HOJE) if e["year"] == 2026]
    assert corrente[0]["pending_publication"] is True
    assert "pending_publication" not in next(
        e for e in list_datasets("dca", hoje=HOJE) if e["year"] == 2020
    )
