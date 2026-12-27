"""``backfill --msc --dias-de-reenvio``: o parâmetro chega ao carregador."""

from __future__ import annotations

from pathlib import Path

import pytest

from siconfi_fetcher.backfill import DIAS_DE_REENVIO

from .conftest import Api

ENTE = 11


@pytest.mark.parametrize(
    ("args", "esperado"), [([], DIAS_DE_REENVIO), (["--dias-de-reenvio", "45"], 45)]
)
def test_cli_repassa_dias_de_reenvio(
    api: Api,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    esperado: int,
) -> None:
    from typer.testing import CliRunner

    from siconfi_fetcher import plugin
    from siconfi_fetcher.backfill import ResultadoBackfill

    recebido: dict[str, object] = {}

    def falso(*_a: object, **kw: object) -> ResultadoBackfill:
        recebido.update(kw)
        return ResultadoBackfill()

    monkeypatch.setattr(plugin, "executar_msc", falso)
    resultado = CliRunner().invoke(
        plugin.fetcher.app,
        ["backfill", "--msc", "-o", str(tmp_path), "--ente", str(ENTE), *args],
    )
    assert resultado.exit_code == 0, resultado.output
    assert recebido["dias_de_reenvio"] == esperado
