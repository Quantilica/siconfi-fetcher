"""``backfill --msc --dias-de-reenvio``: o parâmetro chega ao carregador."""

from __future__ import annotations

from pathlib import Path

import pytest

from siconfi_fetcher.backfill import (
    DIAS_DE_REENVIO,
    INTERVALO_RECONSULTA_HORAS,
)

from .conftest import Api

ENTE = 11


@pytest.mark.parametrize(
    ("args", "esperado"), [([], DIAS_DE_REENVIO), (["--dias-de-reenvio", "75"], 75)]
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
    assert recebido["intervalo_reconsulta_horas"] == INTERVALO_RECONSULTA_HORAS
    # o valor em uso aparece na linha de início
    assert f"dias de reenvio {esperado}" in " ".join(resultado.output.split())


def _invocar(api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str):
    from typer.testing import CliRunner

    from siconfi_fetcher import plugin
    from siconfi_fetcher.backfill import ResultadoBackfill

    chamadas: list[dict[str, object]] = []

    def falso(*_a: object, **kw: object) -> ResultadoBackfill:
        chamadas.append(kw)
        return ResultadoBackfill()

    monkeypatch.setattr(plugin, "executar_msc", falso)
    resultado = CliRunner().invoke(
        plugin.fetcher.app,
        ["backfill", "--msc", "-o", str(tmp_path), "--ente", str(ENTE), *args],
    )
    return resultado, chamadas


@pytest.mark.parametrize("dias", ["0", "30", "59"])
def test_cli_recusa_prazo_curto_sem_confirmacao(
    api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dias: str
) -> None:
    resultado, chamadas = _invocar(
        api, tmp_path, monkeypatch, "--dias-de-reenvio", dias
    )
    assert resultado.exit_code == 2
    assert "--aceitar-prazo-curto" in " ".join(resultado.output.split())
    assert chamadas == [] and api.pedidos == []  # nem consulta a lista de entes


def test_cli_aceita_prazo_curto_com_confirmacao_e_o_limite_sem_ela(
    api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    resultado, chamadas = _invocar(
        api,
        tmp_path,
        monkeypatch,
        "--dias-de-reenvio",
        "30",
        "--aceitar-prazo-curto",
    )
    assert resultado.exit_code == 0, resultado.output
    assert chamadas[0]["dias_de_reenvio"] == 30
    resultado, chamadas = _invocar(
        api, tmp_path, monkeypatch, "--dias-de-reenvio", "60"
    )
    assert resultado.exit_code == 0, resultado.output
    assert chamadas[0]["dias_de_reenvio"] == 60


def test_cli_repassa_o_intervalo_de_reconsulta(
    api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    resultado, chamadas = _invocar(
        api, tmp_path, monkeypatch, "--intervalo-reconsulta-horas", "6"
    )
    assert resultado.exit_code == 0, resultado.output
    assert chamadas[0]["intervalo_reconsulta_horas"] == 6
