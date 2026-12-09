"""``inventory()`` do conversor: o que cada bruto alimenta, e o que fica de fora."""

from __future__ import annotations

from pathlib import Path

import pytest
from quantilica.core.lake import Planned, converter_inventory

from siconfi_fetcher.lake import DATASETS, converter

from .fabrica import construir_bruto


@pytest.fixture
def bruto(tmp_path: Path) -> Path:
    return construir_bruto(tmp_path / "bruto")


def _por_caminho(itens: list[Planned]) -> dict[Path, Planned]:
    return {Path(i.path): i for i in itens}


def _escrever(path: Path, conteudo: bytes = b"") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(conteudo)
    return path


def test_cada_bruto_vai_para_o_dataset_da_sua_pasta(bruto: Path) -> None:
    itens = _por_caminho(converter.inventory(bruto))
    assert len(itens) == len(DATASETS)
    for dataset in DATASETS:
        for path in (bruto / dataset).glob("*.jsonl.gz"):
            assert itens[path] == Planned(path, dataset=dataset)


def test_versao_anterior_e_superada_e_manifesto_e_resto_ficam_de_fora(
    bruto: Path,
) -> None:
    antigo = _escrever(bruto / "dca" / "dca_2024_estados-capitais@20261101.jsonl.gz")
    resto = _escrever(bruto / "dca" / "dca_2024_estados-capitais@20261210.jsonl.gz.tmp")
    itens = _por_caminho(converter.inventory(bruto))
    assert itens[antigo] == Planned(antigo, skip_reason="superado")
    assert resto not in itens
    assert not any(str(p).endswith(".manifest.json") for p in itens)


def test_arquivo_fora_dos_datasets_e_nao_tabular_e_o_estado_do_backfill_nao_entra(
    bruto: Path,
) -> None:
    lixo = _escrever(bruto / "leia-me.txt", b"x")
    _escrever(bruto / ".backfill" / "msc.json", b"{}")
    _escrever(bruto / ".backfill" / "msc" / "35_2025.jsonl", b"{}")
    itens = _por_caminho(converter.inventory(bruto))
    assert itens[lixo] == Planned(lixo, skip_reason="nao_tabular")
    assert not any(".backfill" in p.parts for p in itens)


def test_pasta_inexistente_e_vazia(tmp_path: Path) -> None:
    assert converter.inventory(tmp_path / "nada") == []


def test_o_inventario_do_core_enxerga_o_conversor(bruto: Path) -> None:
    itens = converter_inventory(converter, bruto)
    assert itens is not None and len(itens) == len(DATASETS)


def test_todo_bruto_com_dataset_vira_parquet(bruto: Path, tmp_path: Path) -> None:
    """O inventário e o ``convert`` concordam."""
    lago = tmp_path / "lake"
    assert converter.convert(bruto, lago).errors == []
    previstos = [
        i for i in converter.inventory(bruto) if i.dataset and not i.skip_reason
    ]
    assert len(previstos) == len(DATASETS)
    pastas = {p.parent for p in (lago / "siconfi").rglob("*.parquet")}
    assert pastas  # cada dataset gravou ao menos uma partição
    for dataset in DATASETS:
        assert list((lago / "siconfi" / dataset).rglob("*.parquet")), dataset
