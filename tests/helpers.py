"""Utilitários dos testes."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from siconfi_fetcher.bruto import ler_linhas, ultima_versao


def canonico(row: dict[str, Any]) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


def linhas_do_bruto(saida: Path, datasets: tuple[str, ...]) -> Counter[str]:
    """Todas as linhas da versão vigente de cada bruto dos ``datasets``."""
    contagem: Counter[str] = Counter()
    for dataset in datasets:
        pasta = saida / dataset
        if not pasta.is_dir():
            continue
        vistos: set[str] = set()
        for arquivo in sorted(pasta.iterdir()):
            if arquivo.name.endswith((".manifest.json", ".tmp")):
                continue
            vigente = ultima_versao(pasta, arquivo.name)
            if vigente is None or vigente.name in vistos:
                continue
            vistos.add(vigente.name)
            contagem.update(canonico(r) for r in ler_linhas(vigente))
    return contagem
