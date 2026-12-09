"""Gravação do bruto: bytes determinísticos e versão nova só quando o dado muda."""

from __future__ import annotations

import datetime as dt
import gzip
from pathlib import Path

from quantilica.core.manifests import read_manifest_sidecar

from siconfi_fetcher.bruto import (
    gravar_versao,
    ler_linhas,
    serializar,
    ultima_versao,
    verificado_em,
)

LINHAS = [{"b": 2, "ç": "ã"}, {"a": 1}, {"b": 2, "ç": "ã"}]
AGORA = dt.datetime(2026, 12, 9, 10, 0, tzinfo=dt.UTC)


def _gravar(pasta: Path, linhas, dia: str = "20261209", **kw):
    return gravar_versao(
        pasta / f"dca_2024_estados-capitais@{dia}.jsonl.gz",
        linhas,
        dataset_id="dca",
        url="http://x/dca",
        source_id="siconfi",
        producer="siconfi",
        agora=kw.pop("agora", AGORA),
    )


def test_a_serializacao_nao_depende_da_ordem_e_guarda_as_repetidas() -> None:
    assert serializar(LINHAS) == serializar(list(reversed(LINHAS)))
    assert serializar(LINHAS).count(b"\n") == 3  # a linha repetida continua repetida
    assert "ã".encode() in serializar(LINHAS)  # UTF-8, não ã


def test_primeira_gravacao_cria_arquivo_e_manifesto(tmp_path: Path) -> None:
    g = _gravar(tmp_path, LINHAS)
    assert g.status == "created" and g.linhas == 3
    assert g.path.name == "dca_2024_estados-capitais@20261209.jsonl.gz"
    assert sorted(map(str, ler_linhas(g.path))) == sorted(map(str, LINHAS))
    manifest = read_manifest_sidecar(g.path)
    assert manifest is not None
    assert manifest.content_sha256 == g.content_sha256
    assert manifest.metadata["linhas"] == 3
    assert verificado_em(manifest) == AGORA
    assert not list(tmp_path.glob("*.tmp"))


def test_mesmo_dado_nao_gera_arquivo_novo_so_anota_a_conferencia(
    tmp_path: Path,
) -> None:
    primeiro = _gravar(tmp_path, LINHAS)
    depois = dt.datetime(2026, 12, 10, 10, 0, tzinfo=dt.UTC)
    segundo = _gravar(tmp_path, list(reversed(LINHAS)), "20261210", agora=depois)
    assert segundo.status == "unchanged"
    assert segundo.path == primeiro.path
    assert sorted(p.name for p in tmp_path.glob("*.jsonl.gz")) == [primeiro.path.name]
    manifest = read_manifest_sidecar(primeiro.path)
    assert manifest is not None and verificado_em(manifest) == depois


def test_dado_diferente_guarda_as_duas_versoes_lado_a_lado(tmp_path: Path) -> None:
    a = _gravar(tmp_path, LINHAS)
    b = _gravar(tmp_path, [*LINHAS, {"novo": 1}], "20261210")
    assert b.status == "updated" and b.path != a.path
    assert ler_linhas(a.path) != ler_linhas(b.path)
    assert ultima_versao(tmp_path, a.path.name) == b.path


def test_segunda_coleta_do_dia_com_dado_diferente_ganha_a_hora(tmp_path: Path) -> None:
    _gravar(tmp_path, LINHAS)
    b = _gravar(
        tmp_path, [{"x": 1}], agora=dt.datetime(2026, 12, 9, 15, 30, 5, tzinfo=dt.UTC)
    )
    assert b.path.name == "dca_2024_estados-capitais@20261209T153005.jsonl.gz"
    assert ultima_versao(tmp_path, b.path.name) == b.path


def test_o_gzip_nao_leva_data_e_os_bytes_se_repetem(tmp_path: Path) -> None:
    a = _gravar(tmp_path / "a", LINHAS)
    b = _gravar(tmp_path / "b", LINHAS, agora=AGORA + dt.timedelta(days=3))
    assert a.path.read_bytes() == b.path.read_bytes()
    assert gzip.decompress(a.path.read_bytes()) == serializar(LINHAS)
