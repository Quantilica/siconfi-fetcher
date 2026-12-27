"""Backfill da MSC: o ano só fecha depois do prazo de entrega dos últimos meses."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from quantilica.core.http import HttpClient

from siconfi_fetcher.backfill import (
    DIAS_DE_REENVIO,
    Checkpoint,
    Parada,
    Unidade,
    ano_encerrado,
    executar_msc,
    unidade_final,
    unidades_do_grupo,
)
from siconfi_fetcher.client import SiconfiApi
from siconfi_fetcher.coleta import entes_de

from .conftest import Api, entes_falsos, linhas_msc, registrar_msc
from .helpers import linhas_do_bruto

ENTE = 11
ENDPOINTS = ("msc_patrimonial", "msc_orcamentaria", "msc_controle")
POR_MES = 8  # classes por mês (movimento)


def D(ano: int, mes: int, dia: int) -> dt.date:
    return dt.date(ano, mes, dia)


def _entes():
    return [e for e in entes_de(entes_falsos()) if e.cod_ibge == ENTE]


def _msc(api: Api) -> int:
    return sum(api.contar(e) for e in ENDPOINTS)


def _rodar(api: Api, cliente: HttpClient, saida: Path, hoje: dt.date, **kw):
    kw.setdefault("ano_inicio", 2026)
    kw.setdefault("ano_fim", 2026)
    return executar_msc(
        SiconfiApi(cliente, api.url),
        saida,
        _entes(),
        parada=Parada(),
        hoje=hoje,
        **kw,
    )


def _sem_novembro_e_dezembro(api: Api, entregue: dict[str, bool]) -> None:
    """Novembro e dezembro de 2026 só têm linhas depois de ``entregue['sim']``."""

    def gerador(params: dict[str, str]):
        if params["me_referencia"] in ("11", "12") and not entregue["sim"]:
            return []
        return linhas_msc(params)

    for endpoint in ENDPOINTS:
        api.geradores[endpoint] = gerador


def _checkpoint(saida: Path) -> Checkpoint:
    cp = Checkpoint(saida / ".backfill" / "msc.json")
    cp.carregar()
    return cp


def _jornal(saida: Path) -> Path:
    return saida / ".backfill" / "msc" / f"{ENTE}_2026.jsonl"


# --- a regra do ano ---------------------------------------------------------------


def test_ano_encerrado_so_depois_de_dezembro_mais_o_prazo() -> None:
    assert DIAS_DE_REENVIO == 90
    # 31/12/2026 + 90 dias = 31/03/2027: o dia 31 ainda é prazo, 1º de abril encerra
    assert not ano_encerrado(2026, D(2026, 12, 31))
    assert not ano_encerrado(2026, D(2027, 1, 20))
    assert not ano_encerrado(2026, D(2027, 3, 31))
    assert ano_encerrado(2026, D(2027, 4, 1))
    # o prazo é parâmetro
    assert ano_encerrado(2026, D(2027, 1, 20), dias_de_reenvio=15)
    assert not ano_encerrado(2026, D(2027, 1, 20), dias_de_reenvio=30)


@pytest.mark.parametrize("ano", range(2013, 2026))
def test_anos_ja_encerrados_da_carga_em_curso_continuam_encerrados(ano: int) -> None:
    # a carga em curso (dez/2026) e qualquer dia até a virada de 2027
    for hoje in (D(2026, 12, 9), D(2026, 12, 26), D(2027, 1, 2), D(2027, 3, 31)):
        assert ano_encerrado(ano, hoje)


def test_unidade_final_antiga_nao_mudou() -> None:
    antiga = Unidade(35, 2025, 3, 5)
    recente = Unidade(35, 2026, 12, 5)
    assert unidade_final(antiga, 0, D(2026, 12, 9))
    assert not unidade_final(recente, 0, D(2027, 1, 20))
    assert unidade_final(recente, 3, D(2027, 1, 20))
    assert unidade_final(recente, 0, D(2027, 4, 1))


# --- janeiro de 2027 com 2026 em aberto ---------------------------------------------


def test_janeiro_de_2027_nao_fecha_2026_e_cobra_novembro_e_dezembro_de_novo(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _sem_novembro_e_dezembro(api, entregue)

    primeira = _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert primeira.motivo_da_parada == "concluido"
    assert primeira.grupos_concluidos == 0 and primeira.grupos_abertos == 1
    assert f"{ENTE}:2026" not in _checkpoint(tmp_path).completed
    assert _jornal(tmp_path).is_file()  # o jornal fica para a próxima passada
    meses = {
        json.loads(k)["mes_referencia"]
        for k in linhas_do_bruto(tmp_path, ("msc-movimento",))
    }
    assert meses == set(range(1, 11))

    # os entes entregam: só novembro e dezembro (2 x 8 consultas) voltam a ser pedidas
    entregue["sim"] = True
    api.pedidos.clear()
    segunda = _rodar(api, cliente, tmp_path, D(2027, 2, 10))
    assert _msc(api) == 2 * POR_MES
    assert {p["me_referencia"] for _e, p in api.pedidos} == {"11", "12"}
    assert segunda.grupos_abertos == 1 and segunda.grupos_concluidos == 0
    meses = {
        json.loads(k)["mes_referencia"]
        for k in linhas_do_bruto(tmp_path, ("msc-movimento",))
    }
    assert meses == set(range(1, 13))

    # entregue tudo, mas o prazo não passou: continua em aberto, sem pedir nada
    api.pedidos.clear()
    terceira = _rodar(api, cliente, tmp_path, D(2027, 3, 31))
    assert _msc(api) == 0
    assert terceira.grupos_abertos == 1 and terceira.grupos_concluidos == 0
    assert f"{ENTE}:2026" not in _checkpoint(tmp_path).completed


def test_depois_do_prazo_o_ano_fecha_mesmo_com_o_mes_vazio(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _sem_novembro_e_dezembro(api, entregue)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20))

    # 1º de abril: o ente nunca entregou; é vazio de verdade e o ano fecha sem consulta
    api.pedidos.clear()
    fim = _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert _msc(api) == 0
    assert fim.grupos_concluidos == 1 and fim.grupos_abertos == 0
    assert f"{ENTE}:2026" in _checkpoint(tmp_path).completed
    assert not _jornal(tmp_path).exists()

    # fechado, fechado fica
    api.pedidos.clear()
    _rodar(api, cliente, tmp_path, D(2027, 4, 2))
    assert api.pedidos == []


def test_entrega_tardia_dentro_do_prazo_entra_e_depois_fecha(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _sem_novembro_e_dezembro(api, entregue)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    entregue["sim"] = True
    api.pedidos.clear()
    fim = _rodar(api, cliente, tmp_path, D(2027, 3, 1))  # ainda no prazo
    assert fim.grupos_concluidos == 0
    api.pedidos.clear()
    fim = _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert _msc(api) == 0 and fim.grupos_concluidos == 1
    esperado = len(unidades_do_grupo(ENTE, 2026, D(2027, 4, 1)))
    assert esperado == 12 * POR_MES + POR_MES  # 12 meses + saldo inicial de janeiro


def test_dias_de_reenvio_menor_fecha_antes(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    fim = _rodar(api, cliente, tmp_path, D(2027, 1, 20), dias_de_reenvio=15)
    assert fim.grupos_concluidos == 1 and fim.grupos_abertos == 0


# --- carga em curso: anos antigos e checkpoint antigo ---------------------------------


def test_anos_antigos_fecham_numa_passada_mesmo_em_janeiro_de_2027(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    for hoje in (D(2026, 12, 26), D(2027, 1, 20)):
        saida = tmp_path / str(hoje)
        fim = _rodar(api, cliente, saida, hoje, ano_inicio=2024, ano_fim=2025)
        assert fim.grupos_concluidos == 2 and fim.grupos_abertos == 0
        assert _checkpoint(saida).completed == {f"{ENTE}:2024", f"{ENTE}:2025"}
        assert list((saida / ".backfill" / "msc").glob("*.jsonl")) == []


def test_checkpoint_antigo_continua_sendo_lido_e_respeitado(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """Checkpoint escrito pela versão anterior (formato do P5), com falha registrada."""
    registrar_msc(api)
    pasta = tmp_path / ".backfill"
    pasta.mkdir(parents=True)
    antigo = {
        "name": "msc",
        "updated_at": "2026-12-25T21:40:00+00:00",
        "completed": [f"{ENTE}:2024", "9999999:2013"],
        "failed": {f"{ENTE}:2023": "11:2023:3:1:period_change: HTTP 502"},
    }
    (pasta / "msc.json").write_text(json.dumps(antigo, indent=1), encoding="utf-8")

    fim = _rodar(api, cliente, tmp_path, D(2026, 12, 26), ano_inicio=2023, ano_fim=2025)

    # 2024 estava no checkpoint: nenhuma consulta dele
    assert not any(p["an_referencia"] == "2024" for _e, p in api.pedidos)
    assert {p["an_referencia"] for _e, p in api.pedidos} == {"2023", "2025"}
    assert fim.grupos_concluidos == 2
    novo = json.loads((pasta / "msc.json").read_text(encoding="utf-8"))
    # mesmo formato e mesmas chaves; o que era concluído continua, a falha sanada sai
    assert set(novo) == set(antigo)
    assert novo["name"] == "msc"
    assert novo["completed"] == sorted(
        [f"{ENTE}:2023", f"{ENTE}:2024", f"{ENTE}:2025", "9999999:2013"]
    )
    assert novo["failed"] == {}


def test_jornal_aberto_de_ano_antigo_e_retomado_do_ponto(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """Retomada de um grupo de 2025 parado no meio (o caso da carga em curso)."""
    registrar_msc(api)
    parada = Parada()
    contador = {"n": 0}

    def parar(endpoint: str, _p: dict[str, str]) -> None:
        contador["n"] += 1
        if contador["n"] == 30:
            parada.pedir()

    api.ao_receber = parar
    executar_msc(
        SiconfiApi(cliente, api.url),
        tmp_path,
        _entes(),
        parada=parada,
        hoje=D(2026, 12, 26),
        ano_inicio=2025,
        ano_fim=2025,
    )
    assert (tmp_path / ".backfill" / "msc" / f"{ENTE}_2025.jsonl").is_file()
    api.ao_receber = None
    vistos = len(api.pedidos)
    fim = _rodar(api, cliente, tmp_path, D(2027, 1, 20), ano_inicio=2025, ano_fim=2025)
    assert fim.grupos_concluidos == 1
    assert len(api.pedidos) - vistos < 104  # só o que faltava
    assert _checkpoint(tmp_path).completed == {f"{ENTE}:2025"}
