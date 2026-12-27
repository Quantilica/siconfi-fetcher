"""Backfill da MSC: o ano só fecha depois do prazo de entrega dos últimos meses."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from quantilica.core.http import HttpClient

from siconfi_fetcher import backfill
from siconfi_fetcher.backfill import (
    DIAS_DE_REENVIO,
    Checkpoint,
    Jornal,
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


def T(ano: int, mes: int, dia: int, hora: int = 12) -> dt.datetime:
    return dt.datetime(ano, mes, dia, hora, tzinfo=dt.UTC)


def _entes():
    return [e for e in entes_de(entes_falsos()) if e.cod_ibge == ENTE]


def _msc(api: Api) -> int:
    return sum(api.contar(e) for e in ENDPOINTS)


def _meses_pedidos(api: Api) -> set[str]:
    return {p["me_referencia"] for _e, p in api.pedidos}


def _rodar(
    api: Api,
    cliente: HttpClient,
    saida: Path,
    hoje: dt.date,
    *,
    hora: int = 12,
    **kw,
):
    """Uma passada com o relógio no dia ``hoje`` (hora UTC ``hora``)."""
    kw.setdefault("ano_inicio", 2026)
    kw.setdefault("ano_fim", 2026)
    agora = T(hoje.year, hoje.month, hoje.day, hora)
    return executar_msc(
        SiconfiApi(cliente, api.url),
        saida,
        _entes(),
        parada=Parada(),
        hoje=hoje,
        relogio=lambda: agora,
        **kw,
    )


def _vazio_em(api: Api, entregue: dict[str, bool], meses=("11", "12")) -> None:
    """Os ``meses`` de 2026 só têm linhas depois de ``entregue['sim']``."""

    def gerador(params: dict[str, str]):
        if params["me_referencia"] in meses and not entregue["sim"]:
            return []
        return linhas_msc(params)

    for endpoint in ENDPOINTS:
        api.geradores[endpoint] = gerador


def _checkpoint(saida: Path) -> Checkpoint:
    cp = Checkpoint(saida / ".backfill" / "msc.json")
    cp.carregar()
    return cp


def _jornal(saida: Path, ano: int = 2026) -> Path:
    return saida / ".backfill" / "msc" / f"{ENTE}_{ano}.jsonl"


def _meses_do_bruto(saida: Path) -> set[int]:
    return {
        json.loads(k)["mes_referencia"]
        for k in linhas_do_bruto(saida, ("msc-movimento",))
    }


# --- a regra do ano --------------------------------------------------------------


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


def test_unidade_final_sem_data_da_consulta_segue_o_ano() -> None:
    antiga = Unidade(35, 2025, 3, 5)
    recente = Unidade(35, 2026, 12, 5)
    assert unidade_final(antiga, 0, D(2026, 12, 9))
    assert not unidade_final(recente, 0, D(2027, 1, 20))
    assert unidade_final(recente, 3, D(2027, 1, 20))
    assert unidade_final(recente, 0, D(2027, 4, 1))
    # registro antigo de um mês velho, mas de ano ainda aberto: não é final
    assert not unidade_final(Unidade(35, 2026, 3, 5), 0, D(2027, 1, 20))


def test_unidade_final_com_data_conta_a_idade_na_hora_da_consulta() -> None:
    dez = Unidade(35, 2026, 12, 5)
    # consultada em janeiro: o vazio não é definitivo, mesmo anos depois
    assert not unidade_final(dez, 0, D(2030, 1, 1), 90, T(2027, 1, 20))
    # consultada depois do prazo: é
    assert unidade_final(dez, 0, D(2027, 4, 1), 90, T(2027, 4, 1))
    assert not unidade_final(dez, 0, D(2027, 4, 1), 90, T(2027, 3, 31))
    assert unidade_final(dez, 0, D(2027, 1, 20), 15, T(2027, 1, 20))


# --- janeiro de 2027 com 2026 em aberto ------------------------------------------


def test_janeiro_de_2027_nao_fecha_2026_e_cobra_novembro_e_dezembro_de_novo(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _vazio_em(api, entregue)

    primeira = _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert primeira.motivo_da_parada == "concluido"
    assert primeira.grupos_concluidos == 0 and primeira.grupos_abertos == 1
    assert f"{ENTE}:2026" not in _checkpoint(tmp_path).completed
    assert _jornal(tmp_path).is_file()  # o jornal fica para a próxima passada
    assert _meses_do_bruto(tmp_path) == set(range(1, 11))

    # os entes entregam: só novembro e dezembro (2 x 8 consultas) voltam a ser pedidas
    entregue["sim"] = True
    api.pedidos.clear()
    segunda = _rodar(api, cliente, tmp_path, D(2027, 2, 10))
    assert _msc(api) == 2 * POR_MES
    assert _meses_pedidos(api) == {"11", "12"}
    assert segunda.grupos_abertos == 1 and segunda.grupos_concluidos == 0
    assert _meses_do_bruto(tmp_path) == set(range(1, 13))

    # entregue tudo, mas o prazo não passou: continua em aberto, sem pedir nada
    api.pedidos.clear()
    terceira = _rodar(api, cliente, tmp_path, D(2027, 3, 31))
    assert _msc(api) == 0
    assert terceira.grupos_abertos == 1 and terceira.grupos_concluidos == 0
    assert f"{ENTE}:2026" not in _checkpoint(tmp_path).completed

    # passado o prazo, com tudo entregue, fecha sem consulta
    api.pedidos.clear()
    quarta = _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert _msc(api) == 0 and quarta.grupos_concluidos == 1
    assert f"{ENTE}:2026" in _checkpoint(tmp_path).completed


def test_dezembro_vazio_na_ultima_consulta_e_entregue_depois_nao_fica_vazio(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """O vazio consultado em janeiro não vira definitivo só porque abril chegou."""
    entregue = {"sim": False}
    _vazio_em(api, entregue)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert _meses_do_bruto(tmp_path) == set(range(1, 11))

    entregue["sim"] = True  # entrega em 30/01; a próxima passada só vem em 1º/04
    api.pedidos.clear()
    fim = _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert _msc(api) == 2 * POR_MES and _meses_pedidos(api) == {"11", "12"}
    assert fim.grupos_concluidos == 1
    assert _meses_do_bruto(tmp_path) == set(range(1, 13))
    assert f"{ENTE}:2026" in _checkpoint(tmp_path).completed
    assert not _jornal(tmp_path).exists()


def test_depois_do_prazo_o_mes_nunca_entregue_e_refeito_uma_vez_e_o_ano_fecha(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _vazio_em(api, entregue)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20))

    api.pedidos.clear()
    fim = _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert _msc(api) == 2 * POR_MES  # a consulta de janeiro era cedo demais
    assert fim.grupos_concluidos == 1 and fim.grupos_abertos == 0
    assert _meses_do_bruto(tmp_path) == set(range(1, 11))
    assert f"{ENTE}:2026" in _checkpoint(tmp_path).completed
    assert not _jornal(tmp_path).exists()

    api.pedidos.clear()  # fechado, fechado fica
    _rodar(api, cliente, tmp_path, D(2027, 4, 2))
    assert api.pedidos == []


def test_primeira_consulta_depois_do_prazo_fecha_o_ano_numa_passada(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _vazio_em(api, entregue)
    fim = _rodar(api, cliente, tmp_path, D(2027, 4, 2))
    assert _msc(api) == 104  # cada unidade uma vez
    assert fim.grupos_concluidos == 1
    assert f"{ENTE}:2026" in _checkpoint(tmp_path).completed


def test_linha_antiga_sem_data_de_ano_em_aberto_volta_a_ser_consultada_uma_vez(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """Jornal da versão anterior (sem ``d``): o vazio de ano aberto não é final."""
    registrar_msc(api)
    jornal = Jornal(_jornal(tmp_path))
    for u in unidades_do_grupo(ENTE, 2026, D(2027, 1, 20)):
        vazio = u.mes in (3, 11, 12)
        rows = [] if vazio else linhas_msc(_params(u))
        jornal.acrescentar(u.chave, rows)  # sem a data da consulta

    _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert _meses_pedidos(api) == {"3", "11", "12"}
    assert _msc(api) == 3 * POR_MES
    # a releitura grava a data: março, vazio e velho, não volta
    api.pedidos.clear()
    _rodar(api, cliente, tmp_path, D(2027, 2, 10))
    assert _meses_pedidos(api) == set()


def _params(u: Unidade) -> dict[str, str]:
    return {
        "id_ente": str(u.ente),
        "an_referencia": str(u.ano),
        "me_referencia": str(u.mes),
        "classe_conta": str(u.classe),
        "id_tv": u.tipo_valor,
        "co_tipo_matriz": "MSCC",
    }


# --- intervalo mínimo e consolidação ---------------------------------------------


def test_unidade_vazia_consultada_ha_menos_de_24h_nao_e_consultada_de_novo(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _vazio_em(api, entregue)
    D0 = D(2027, 1, 20)
    _rodar(api, cliente, tmp_path, D0, hora=8)

    entregue["sim"] = True  # entregue, mas a passada seguinte é do mesmo dia
    api.pedidos.clear()
    _rodar(api, cliente, tmp_path, D0, hora=18)
    assert api.pedidos == []
    # 24 h depois, volta
    _rodar(api, cliente, tmp_path, D(2027, 1, 21), hora=8)
    assert _meses_pedidos(api) == {"11", "12"} and _msc(api) == 2 * POR_MES
    assert _meses_do_bruto(tmp_path) == set(range(1, 13))


def test_intervalo_de_reconsulta_e_parametro(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    entregue = {"sim": False}
    _vazio_em(api, entregue)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20), hora=8)
    api.pedidos.clear()
    _rodar(
        api,
        cliente,
        tmp_path,
        D(2027, 1, 20),
        hora=18,
        intervalo_reconsulta_horas=6,
    )
    assert _meses_pedidos(api) == {"11", "12"}  # 10 h > 6 h


def test_grupo_em_aberto_sem_linha_nova_nao_e_consolidado_de_novo(
    api: Api,
    cliente: HttpClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chamadas: list[int] = []
    original = backfill._consolidar

    def contar(*a, **kw):
        chamadas.append(1)
        return original(*a, **kw)

    monkeypatch.setattr(backfill, "_consolidar", contar)
    entregue = {"sim": False}
    _vazio_em(api, entregue)

    _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert len(chamadas) == 1
    # outro dia, o vazio é refeito e continua vazio: nada a consolidar
    api.pedidos.clear()
    segunda = _rodar(api, cliente, tmp_path, D(2027, 1, 22))
    assert _msc(api) == 2 * POR_MES
    assert len(chamadas) == 1 and segunda.brutos == []
    assert segunda.grupos_abertos == 1
    # e nem a passada sem consulta alguma
    _rodar(api, cliente, tmp_path, D(2027, 1, 22), hora=13)
    assert len(chamadas) == 1
    # chegou linha: consolida
    entregue["sim"] = True
    _rodar(api, cliente, tmp_path, D(2027, 1, 25))
    assert len(chamadas) == 2
    assert _meses_do_bruto(tmp_path) == set(range(1, 13))
    # o fim do prazo fecha e consolida, e a marca some com o jornal
    _rodar(api, cliente, tmp_path, D(2027, 4, 1))
    assert len(chamadas) == 3
    assert list(_jornal(tmp_path).parent.glob("*")) == []


def test_jornal_com_linhas_e_sem_marca_e_consolidado(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """Morte entre a última gravação e a consolidação: a retomada consolida."""
    registrar_msc(api)
    jornal = Jornal(_jornal(tmp_path))
    for u in unidades_do_grupo(ENTE, 2026, D(2027, 1, 20)):
        jornal.acrescentar(u.chave, linhas_msc(_params(u)), T(2027, 1, 20))
    assert _meses_do_bruto(tmp_path) == set()
    _rodar(api, cliente, tmp_path, D(2027, 1, 21))
    assert api.pedidos == []
    assert _meses_do_bruto(tmp_path) == set(range(1, 13))


def test_reiniciar_apaga_tambem_a_marca(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20))
    assert _jornal(tmp_path).with_suffix(".consolidado").is_file()
    _rodar(api, cliente, tmp_path, D(2027, 1, 20), reiniciar=True)
    assert _msc(api) == 2 * 104  # tudo de novo
    assert _jornal(tmp_path).with_suffix(".consolidado").is_file()


# --- parâmetro não padrão --------------------------------------------------------


@pytest.mark.parametrize(
    ("dias", "voltam"),
    [
        (30, {"11"}),
        (60, {"10", "11"}),
        (90, {"9", "10", "11"}),
        (120, {"8", "9", "10", "11"}),
    ],
)
def test_dias_de_reenvio_decide_quais_unidades_voltam_a_ser_pedidas(
    api: Api, cliente: HttpClient, tmp_path: Path, dias: int, voltam: set[str]
) -> None:
    """Em 26/12/2026 (ano corrente): agosto a 116 dias, setembro a 87, outubro a 56."""
    _vazio_em(api, {"sim": False}, meses=("8", "9", "10", "11"))
    _rodar(api, cliente, tmp_path, D(2026, 12, 26), dias_de_reenvio=dias)
    api.pedidos.clear()
    _rodar(api, cliente, tmp_path, D(2026, 12, 28), dias_de_reenvio=dias)
    assert _meses_pedidos(api) == voltam
    assert _msc(api) == len(voltam) * POR_MES


# --- carga em curso: anos antigos e checkpoint antigo ----------------------------


def test_anos_antigos_fecham_numa_passada_mesmo_em_janeiro_de_2027(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    for hoje in (D(2026, 12, 26), D(2027, 1, 20)):
        saida = tmp_path / str(hoje)
        fim = _rodar(api, cliente, saida, hoje, ano_inicio=2024, ano_fim=2025)
        assert fim.grupos_concluidos == 2 and fim.grupos_abertos == 0
        assert _checkpoint(saida).completed == {f"{ENTE}:2024", f"{ENTE}:2025"}
        assert list((saida / ".backfill" / "msc").glob("*")) == []


def test_jornais_antigos_sem_data_de_anos_encerrados_nao_geram_pedido_novo(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """A carga em curso: jornais de 2025 e anteriores gravados sem ``d``.

    Vazio velho continua final, o que faltava é pedido, e nada que já estava feito
    é pedido de novo.
    """
    registrar_msc(api)
    jornal25 = Jornal(_jornal(tmp_path, 2025))
    jornal24 = Jornal(_jornal(tmp_path, 2024))
    vazios = (1, 2, 3, 12)
    for ano, jornal in ((2025, jornal25), (2024, jornal24)):
        for u in unidades_do_grupo(ENTE, ano, D(2026, 12, 26)):
            if ano == 2025 and u.mes == 9:
                continue  # parou antes do fim
            vazio = u.mes in vazios and u.tipo_valor == "period_change"
            jornal.acrescentar(u.chave, [] if vazio else linhas_msc(_params(u)))
    # a retomada de um grupo antigo pode ser feita com a marca ausente
    for hoje in (D(2026, 12, 26), D(2027, 1, 20)):
        saida = tmp_path / "copia" / str(hoje)
        saida.mkdir(parents=True)
        (saida / ".backfill").mkdir()
        import shutil

        shutil.copytree(tmp_path / ".backfill" / "msc", saida / ".backfill" / "msc")
        api.pedidos.clear()
        fim = _rodar(api, cliente, saida, hoje, ano_inicio=2024, ano_fim=2025)
        assert {p["me_referencia"] for _e, p in api.pedidos} == {"9"}
        assert _msc(api) == POR_MES
        assert fim.grupos_concluidos == 2 and fim.grupos_abertos == 0
        assert _checkpoint(saida).completed == {f"{ENTE}:2024", f"{ENTE}:2025"}

    # jornal completo e sem data: fecha sem nenhum pedido
    api.pedidos.clear()
    completo = tmp_path / "completo"
    for u in unidades_do_grupo(ENTE, 2024, D(2026, 12, 26)):
        vazio = u.mes in vazios and u.tipo_valor == "period_change"
        Jornal(_jornal(completo, 2024)).acrescentar(
            u.chave, [] if vazio else linhas_msc(_params(u))
        )
    fim = _rodar(api, cliente, completo, D(2026, 12, 26), ano_inicio=2024, ano_fim=2024)
    assert api.pedidos == [] and fim.grupos_concluidos == 1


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
    assert _jornal(tmp_path, 2025).is_file()
    api.ao_receber = None
    vistos = len(api.pedidos)
    fim = _rodar(api, cliente, tmp_path, D(2027, 1, 20), ano_inicio=2025, ano_fim=2025)
    assert fim.grupos_concluidos == 1
    assert len(api.pedidos) - vistos < 104  # só o que faltava
    assert _checkpoint(tmp_path).completed == {f"{ENTE}:2025"}


# --- formato do jornal -----------------------------------------------------------


def test_registro_com_data_e_lido_pelo_leitor_antigo_e_pelo_novo(
    tmp_path: Path,
) -> None:
    jornal = Jornal(tmp_path / "j.jsonl")
    jornal.acrescentar("1:2026:1:1:period_change", [{"a": 1}], T(2027, 1, 20))
    jornal.acrescentar("1:2026:1:2:period_change", [])  # sem data
    with open(jornal.path, "ab") as fh:
        fh.write(b'{"u":"1:2026:1:3:period_change","rows":[],"d":"lixo"}\n')
    assert jornal.consultas() == {
        "1:2026:1:1:period_change": T(2027, 1, 20),
        "1:2026:1:2:period_change": None,
        "1:2026:1:3:period_change": None,
    }
    # o leitor da versão anterior só usa "u" e "rows" (e ignora o resto)
    for linha in jornal.path.read_text(encoding="utf-8").splitlines():
        registro = json.loads(linha)
        assert isinstance(registro["u"], str) and isinstance(registro["rows"], list)
    assert jornal.concluidas() == {
        "1:2026:1:1:period_change": 1,
        "1:2026:1:2:period_change": 0,
        "1:2026:1:3:period_change": 0,
    }


def test_bruto_consolidado_anota_os_dias_de_reenvio(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    _rodar(api, cliente, tmp_path, D(2027, 1, 20), dias_de_reenvio=75)
    manifestos = list((tmp_path / "msc-movimento").glob("*.manifest.json"))
    assert manifestos
    for caminho in manifestos:
        meta = json.loads(caminho.read_text(encoding="utf-8"))["metadata"]
        assert meta["dias_de_reenvio"] == 75
