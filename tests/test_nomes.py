"""Um nome só: grupo, pasta do bruto, dataset do lake e prefixo do arquivo."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

identifiers = pytest.importorskip("quantilica.core.identifiers")

from quantilica.core.lake import file_key  # noqa: E402

from siconfi_fetcher.catalog import GROUP_ALIASES, GROUPS, list_datasets  # noqa: E402
from siconfi_fetcher.lake import converter  # noqa: E402
from siconfi_fetcher.storage import DataRepository  # noqa: E402

HOJE = dt.date(2026, 12, 9)


def test_grupo_pasta_e_dataset_tem_o_mesmo_nome(tmp_path: Path) -> None:
    repo = DataRepository(tmp_path)
    for entry in list_datasets(hoje=HOJE):
        caminho = repo.path_for_entry(entry, last_modified=HOJE)
        pasta = caminho.relative_to(tmp_path).parts[0]
        assert pasta == entry["group"] == entry["base_id"], entry["id"]
        assert caminho.name.startswith((f"{pasta}_", f"{pasta}@")), caminho.name
        assert file_key(caminho) == entry["id"], entry["id"]
    assert {e["group"] for e in list_datasets(hoje=HOJE)} == set(converter.datasets())
    assert set(GROUPS) == set(converter.datasets())


def test_ids_seguem_a_gramatica_e_a_ligacao_e_um_para_um() -> None:
    for dataset in converter.datasets():
        problemas = identifiers.check_dataset_id(
            dataset, source_id="siconfi", strict=True
        )
        assert problemas == [], dataset
    for apelido in GROUP_ALIASES:
        assert identifiers.check_dataset_id(apelido, source_id="siconfi") == []
    pastas = {e["group"] for e in list_datasets(hoje=HOJE)}
    assert (
        identifiers.check_lake_linkage(pastas, converter.datasets(), strict=True) == []
    )


def test_o_nome_do_bruto_da_msc_por_ente_segue_a_norma(tmp_path: Path) -> None:
    caminho = DataRepository(tmp_path).path_for_entry(
        {
            "group": "msc-movimento",
            "base_id": "msc-movimento",
            "year": 2025,
            "slug": "3550308",
        },
        last_modified=HOJE,
    )
    assert caminho.name == "msc-movimento_2025_3550308@20261209.jsonl.gz"
    assert file_key(caminho) == "msc-movimento_2025_3550308"
    assert identifiers.entry_id("msc-movimento", "2025", slug="3550308") == file_key(
        caminho
    )
