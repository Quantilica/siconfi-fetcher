"""Fluxo do ``sync``: consultas, frescor, versões e recusas."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from quantilica.core.exceptions import FetchError
from quantilica.core.http import HttpClient
from quantilica.core.manifests import read_manifest_sidecar

from siconfi_fetcher import catalog
from siconfi_fetcher.bruto import ler_linhas, ultima_versao, verificado_em
from siconfi_fetcher.catalog import list_datasets
from siconfi_fetcher.plugin import SiconfiFetcherApp, fetcher

from .conftest import Api

AGORA = dt.datetime(2026, 12, 9, 9, 0, tzinfo=dt.UTC)


@pytest.fixture
def app(
    api: Api, cliente: HttpClient, monkeypatch: pytest.MonkeyPatch
) -> SiconfiFetcherApp:
    monkeypatch.setattr(fetcher, "client", cliente)
    monkeypatch.setattr(fetcher, "agora", lambda: AGORA)
    monkeypatch.setattr(fetcher, "_entes", None)
    monkeypatch.setattr(fetcher, "_pulados", {})
    return fetcher


def _entrada(grupo: str, **filtro: Any) -> dict[str, Any]:
    for e in list_datasets(grupo, hoje=AGORA.date()):
        if all(e.get(k) == v for k, v in filtro.items()):
            return e
    raise LookupError(filtro)


def _linhas_dca(params: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "exercicio": int(params["an_exercicio"]),
            "cod_ibge": int(params["id_ente"]),
            "valor": 1.5,
        }
    ]


def test_dca_pede_uma_consulta_por_ente_do_recorte(
    app, api: Api, tmp_path: Path
) -> None:
    api.geradores["dca"] = _linhas_dca
    entrada = _entrada("dca", year=2024)
    caminho = app.download_entry(entrada, tmp_path)

    assert caminho.name == "dca_2024_estados-capitais@20261209.jsonl.gz"
    pedidos = [p for e, p in api.pedidos if e == "dca"]
    assert (
        len(pedidos) == 54
    )  # 26 estados + DF + 27 capitais; os municípios menores não
    assert {p["an_exercicio"] for p in pedidos} == {"2024"}
    assert len(ler_linhas(caminho)) == 54
    manifest = read_manifest_sidecar(caminho)
    assert manifest is not None and manifest.dataset_id == "dca"
    assert manifest.metadata["consultas"] == 54


def test_rreo_e_rgf_levam_periodo_tipo_e_poderes(app, api: Api, tmp_path: Path) -> None:
    api.geradores["rreo"] = lambda p: [{"periodo": int(p["nr_periodo"])}]
    api.geradores["rgf"] = lambda p: [{"co_poder": p["co_poder"], "id": p["id_ente"]}]
    rreo = _entrada("rreo", year=2024, periodo=6)
    rgf = _entrada("rgf", year=2024, periodo=3)
    assert rreo["slug"] == "bim6-estados-capitais"
    assert rgf["slug"] == "quad3-estados-capitais"

    app.download_entry(rreo, tmp_path)
    app.download_entry(rgf, tmp_path)

    pedidos_rreo = [p for e, p in api.pedidos if e == "rreo"]
    assert {(p["nr_periodo"], p["co_tipo_demonstrativo"]) for p in pedidos_rreo} == {
        ("6", "RREO")
    }
    pedidos_rgf = [p for e, p in api.pedidos if e == "rgf"]
    # 27 entes estaduais (E, L, J, M, D) e 27 capitais (E, L)
    assert len(pedidos_rgf) == 27 * 5 + 27 * 2
    assert {
        (p["in_periodicidade"], p["co_tipo_demonstrativo"]) for p in pedidos_rgf
    } == {("Q", "RGF")}
    poderes = Counter(p["co_poder"] for p in pedidos_rgf)
    assert poderes == {"E": 54, "L": 54, "J": 27, "M": 27, "D": 27}


def test_entes_e_um_retrato_de_uma_so_consulta(app, api: Api, tmp_path: Path) -> None:
    caminho = app.download_entry(_entrada("entes"), tmp_path)
    assert caminho.name == "entes@20261209.jsonl.gz"
    assert api.contar("entes") == 1
    assert len(ler_linhas(caminho)) == len(api.entes)


def test_segunda_execucao_no_dia_nao_consulta_de_novo(
    app, api: Api, tmp_path: Path
) -> None:
    api.geradores["dca"] = _linhas_dca
    entrada = _entrada("dca", year=2024)
    app.download_entry(entrada, tmp_path)
    antes = len(api.pedidos)

    item = app.check_entry(entrada, tmp_path)
    assert (item.action, item.reason) == ("skip-up-to-date", "verificado-recentemente")
    caminho = app.download_entry(entrada, tmp_path)
    assert len(api.pedidos) == antes
    assert app.download_skip_reason(entrada, caminho) == "verificado-recentemente"


def test_depois_da_janela_o_check_manda_baixar_e_dado_igual_nao_gera_versao(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api.geradores["dca"] = _linhas_dca
    entrada = _entrada("dca", year=2020)  # ano fechado: janela de 30 dias
    primeiro = app.download_entry(entrada, tmp_path)
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=10))
    assert app.check_entry(entrada, tmp_path).action == "skip-up-to-date"
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=36))
    item = app.check_entry(entrada, tmp_path)
    assert (item.action, item.reason) == ("download", "janela-de-revalidacao")

    segundo = app.download_entry(entrada, tmp_path)
    assert segundo == primeiro  # mesmo conteúdo: a versão vigente continua
    assert app.download_skip_reason(entrada, segundo) == "sem-mudanca"
    assert len(list(primeiro.parent.glob("*.jsonl.gz"))) == 1


def test_dado_que_mudou_vira_versao_nova_ao_lado_da_anterior(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api.geradores["dca"] = _linhas_dca
    entrada = _entrada("dca", year=2020)
    primeiro = app.download_entry(entrada, tmp_path)
    api.geradores["dca"] = lambda p: [*_linhas_dca(p), {"retificado": True}]
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=40))
    segundo = app.download_entry(entrada, tmp_path)
    assert segundo != primeiro and primeiro.exists()
    assert ultima_versao(primeiro.parent, primeiro.name) == segundo


def test_resposta_que_encolheu_muito_e_recusada_e_a_vigente_fica(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api.geradores["dca"] = lambda p: [{"i": i, "e": p["id_ente"]} for i in range(10)]
    entrada = _entrada("dca", year=2020)
    app.download_entry(entrada, tmp_path)  # 540 linhas
    api.geradores["dca"] = lambda p: [{"i": 0, "e": p["id_ente"]}]
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=40))
    with pytest.raises(FetchError, match="mantida"):
        app.download_entry(entrada, tmp_path)
    assert len(list((tmp_path / "dca").glob("*.jsonl.gz"))) == 1
    # com --force a redução é aceita
    app.download_entry(entrada, tmp_path, force=True)
    assert len(list((tmp_path / "dca").glob("*.jsonl.gz"))) == 2


def test_periodo_fechado_sem_nenhuma_linha_e_erro(
    app, api: Api, tmp_path: Path
) -> None:
    with pytest.raises(FetchError, match="zero linhas"):
        app.download_entry(_entrada("dca", year=2020), tmp_path)


def test_periodo_corrente_sem_linhas_e_pulado_sem_erro(
    app, api: Api, tmp_path: Path
) -> None:
    entrada = _entrada("rreo", year=2026, periodo=5)
    caminho = app.download_entry(entrada, tmp_path)
    assert not caminho.exists()
    assert app.download_skip_reason(entrada, caminho) == "sem-linhas"


def test_lista_de_entes_truncada_e_recusada(app, api: Api, tmp_path: Path) -> None:
    api.entes = api.entes[:30]
    with pytest.raises(FetchError, match="recusada"):
        app.download_entry(_entrada("dca", year=2024), tmp_path)
    assert api.contar("dca") == 0


def test_msc_nao_baixa_no_sync_e_aponta_o_backfill(
    app, api: Api, tmp_path: Path
) -> None:
    entrada = _entrada("msc-movimento", year=2025)
    assert entrada["download"] is False
    item = app.check_entry(entrada, tmp_path)
    assert item.action == "skip-up-to-date" and "backfill --msc" in item.reason
    app.download_entry(entrada, tmp_path)
    assert api.pedidos == []
    assert "backfill" in (app.download_skip_reason(entrada, tmp_path) or "")


def test_dry_run_nao_faz_requisicao(app, api: Api, tmp_path: Path) -> None:
    app.download_entry(_entrada("dca", year=2024), tmp_path, dry_run=True)
    assert api.pedidos == []


def test_backfill_exige_o_que_carregar(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    resultado = CliRunner().invoke(fetcher.app, ["backfill", "-o", str(tmp_path)])
    assert resultado.exit_code == 2


def test_sync_do_grupo_pela_cli_e_segunda_rodada_sem_requisicao(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from typer.testing import CliRunner

    # a CLI lista o catálogo pela data real; congelada, a virada do ano não muda a conta
    monkeypatch.setattr(catalog, "hoje_utc", lambda: AGORA.date())
    api.geradores["dca"] = _linhas_dca
    saida = tmp_path / "bruto"
    runner = CliRunner()
    primeira = runner.invoke(app.app, ["sync", "dca", "-o", str(saida)])
    assert primeira.exit_code == 0, primeira.output
    anos = len(list_datasets("dca", hoje=AGORA.date()))
    assert len(list((saida / "dca").glob("*.jsonl.gz"))) == anos
    pedidos = len(api.pedidos)
    assert pedidos == anos * 54 + 1  # 54 entes por ano e a lista de entes

    segunda = runner.invoke(app.app, ["sync", "dca", "-o", str(saida)])
    assert segunda.exit_code == 0, segunda.output
    assert len(api.pedidos) == pedidos  # nada a consultar: tudo conferido há pouco

    lista = runner.invoke(app.app, ["list"])
    assert lista.exit_code == 0, lista.output
    assert "msc-movimento" in lista.output


# -- janelas de frescor --------------------------------------------------------


class Relogio:
    """Relógio de teste que o gerador da API faz andar durante a coleta."""

    def __init__(self, inicio: dt.datetime) -> None:
        self.agora = inicio

    def __call__(self) -> dt.datetime:
        return self.agora


def test_tarefa_semanal_reconfere_mesmo_com_coleta_demorada(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relogio = Relogio(AGORA)
    monkeypatch.setattr(app, "agora", relogio)

    def gerador(params: dict[str, str]) -> list[dict[str, Any]]:
        relogio.agora += dt.timedelta(minutes=4)  # a coleta toda leva ~3 h 36 min
        return _linhas_dca(params)

    api.geradores["dca"] = gerador
    entrada = _entrada("dca", year=2026)  # período recente: janela de 7 dias
    caminho = app.download_entry(entrada, tmp_path)
    assert relogio.agora - AGORA > dt.timedelta(hours=3)

    manifest = read_manifest_sidecar(caminho)
    # o carimbo é o início da consulta
    assert manifest is not None and verificado_em(manifest) == AGORA

    # a próxima execução semanal começa 7 dias depois do início da anterior
    relogio.agora = AGORA + dt.timedelta(days=7)
    item = app.check_entry(entrada, tmp_path)
    assert (item.action, item.reason) == ("download", "janela-de-revalidacao")


def test_janela_tem_folga_contra_o_atraso_do_agendador(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api.geradores["dca"] = _linhas_dca
    entrada = _entrada("dca", year=2026)
    app.download_entry(entrada, tmp_path)
    # uma execução semanal que começa um pouco antes do horário da anterior
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=7, hours=-1))
    assert app.check_entry(entrada, tmp_path).action == "download"
    # a folga é de horas, não de dias
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=5))
    assert app.check_entry(entrada, tmp_path).action == "skip-up-to-date"


def test_conferencia_sem_linhas_vale_pela_janela_e_nao_cria_arquivo_de_dado(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entrada = _entrada("rreo", year=2026, periodo=5)  # ainda não publicado
    caminho = app.download_entry(entrada, tmp_path)
    assert app.download_skip_reason(entrada, caminho) == "sem-linhas"
    consultas = len(api.pedidos)
    assert consultas == 54 + 1  # 54 entes e a lista de entes

    # nada de dado no bruto: o lake não ganha arquivo vazio
    assert ultima_versao(caminho.parent, caminho.name) is None
    assert list(tmp_path.rglob("*.jsonl*")) == []

    # a segunda execução, dentro da janela, não repete as 54 consultas
    item = app.check_entry(entrada, tmp_path)
    assert (item.action, item.reason) == ("skip-up-to-date", "sem-linhas")
    assert not item.local_exists
    app.download_entry(entrada, tmp_path)
    assert len(api.pedidos) == consultas
    assert app.download_skip_reason(entrada, caminho) == "sem-linhas"

    # passada a janela, a conferência volta
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=8))
    assert app.check_entry(entrada, tmp_path).action == "download"
    app.download_entry(entrada, tmp_path)
    assert len(api.pedidos) == consultas + 54


def test_quando_a_fonte_publica_o_dado_vira_versao_e_a_conferencia_vazia_some(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entrada = _entrada("rreo", year=2026, periodo=5)
    app.download_entry(entrada, tmp_path)
    api.geradores["rreo"] = lambda p: [{"periodo": int(p["nr_periodo"])}]
    monkeypatch.setattr(app, "agora", lambda: AGORA + dt.timedelta(days=8))
    caminho = app.download_entry(entrada, tmp_path)
    assert caminho.exists() and len(ler_linhas(caminho)) == 54
    assert [p.name for p in caminho.parent.iterdir() if p.name.startswith(".")] == []
    # com a versão gravada, vale o frescor dela
    assert app.check_entry(entrada, tmp_path).reason == "verificado-recentemente"


def test_force_ignora_a_conferencia_sem_linhas(app, api: Api, tmp_path: Path) -> None:
    entrada = _entrada("rreo", year=2026, periodo=5)
    app.download_entry(entrada, tmp_path)
    antes = len(api.pedidos)
    app.download_entry(entrada, tmp_path, force=True)
    assert len(api.pedidos) == antes + 54


def _fechadas() -> list[dict[str, Any]]:
    entradas = [
        e
        for grupo in ("dca", "rreo", "rgf")
        for e in list_datasets(grupo, hoje=AGORA.date())
        if int(e["year"]) < AGORA.year - 1
    ]
    assert len(entradas) > 80
    return entradas


def test_janelas_de_anos_fechados_sao_espalhadas_e_deterministicas(app) -> None:
    entradas = _fechadas()
    janelas = {e["id"]: app._janela(e) for e in entradas}
    base = dt.timedelta(days=30)

    # dentro de ±20% da janela de 30 dias e sem todas iguais
    assert all(base * 0.8 <= j <= base * 1.2 for j in janelas.values())
    assert all(j >= base * 0.8 for j in janelas.values())
    dias = Counter(j // dt.timedelta(days=1) for j in janelas.values())
    assert len(dias) >= 6  # espalhadas por vários dias
    assert max(dias.values()) <= 0.3 * len(entradas)  # nenhum dia concentra tudo

    # o mesmo id dá sempre a mesma janela
    assert {e["id"]: app._janela(e) for e in entradas} == janelas
    # a janela independe do relógio e da ordem da lista
    assert {e["id"]: app._janela(e) for e in reversed(entradas)} == janelas


def test_janelas_do_periodo_recente_nao_sao_espalhadas(app) -> None:
    recentes = [
        e
        for grupo in ("dca", "rreo", "rgf")
        for e in list_datasets(grupo, hoje=AGORA.date())
        if int(e["year"]) >= AGORA.year - 1
    ]
    assert {app._janela(e) for e in recentes} == {dt.timedelta(days=7)}


# -- virada de ano: o período velho que a fonte ainda não publicou não é erro ----------


@pytest.mark.parametrize(
    ("grupo", "filtro"),
    [
        ("dca", {"year": 2026}),
        ("rreo", {"year": 2026, "periodo": 6}),
        ("rgf", {"year": 2026, "periodo": 3}),
    ],
)
def test_periodo_de_2026_sem_linhas_em_janeiro_de_2027_e_pulado_sem_erro(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, grupo, filtro
) -> None:
    janeiro = dt.datetime(2027, 1, 5, 9, 0, tzinfo=dt.UTC)
    monkeypatch.setattr(app, "agora", lambda: janeiro)
    entrada = next(
        e
        for e in list_datasets(grupo, hoje=janeiro.date())
        if all(e.get(k) == v for k, v in filtro.items())
    )
    caminho = app.download_entry(entrada, tmp_path)
    assert not caminho.exists()
    assert app.download_skip_reason(entrada, caminho) == "sem-linhas"


def test_dca_de_2026_sem_linhas_depois_do_prazo_e_da_folga_volta_a_ser_erro(
    app, api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    junho = dt.datetime(2027, 6, 15, 9, 0, tzinfo=dt.UTC)
    monkeypatch.setattr(app, "agora", lambda: junho)
    entrada = next(
        e for e in list_datasets("dca", hoje=junho.date()) if e["year"] == 2026
    )
    with pytest.raises(FetchError, match="zero linhas"):
        app.download_entry(entrada, tmp_path)
