"""Backfill da MSC: checkpoint por unidade, retomada sem duplicar linha."""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter
from pathlib import Path

import pytest
from quantilica.core.http import HttpClient

from siconfi_fetcher.backfill import (
    FALHAS_SEGUIDAS_MAXIMAS,
    Checkpoint,
    FonteIndisponivel,
    Jornal,
    Parada,
    Unidade,
    executar_msc,
    prazo_de,
    unidade_final,
    unidades_do_grupo,
)
from siconfi_fetcher.client import SiconfiApi
from siconfi_fetcher.coleta import entes_de, ordem_do_backfill

from .conftest import Api, entes_falsos, mscs_esperadas, registrar_msc
from .helpers import canonico, linhas_do_bruto

HOJE = dt.date(2026, 12, 9)
DATASETS = ("msc-movimento", "msc-saldo-inicial")
ENTE_A, ENTE_B = 11, 2_000_000


def _entes(*codigos: int):
    return [e for e in entes_de(entes_falsos()) if e.cod_ibge in codigos]


def _esperado(entes: list[int], anos: list[int]) -> Counter[str]:
    return Counter(canonico(r) for r in mscs_esperadas(entes, anos, 2026, 12))


def _rodar(api: Api, cliente: HttpClient, saida: Path, entes, parada=None, **kw):
    return executar_msc(
        SiconfiApi(cliente, api.url),
        saida,
        entes,
        parada=parada or Parada(),
        hoje=HOJE,
        ano_inicio=2024,
        ano_fim=2025,
        **kw,
    )


def test_unidades_do_grupo_tem_oito_classes_por_mes_e_o_saldo_de_janeiro() -> None:
    unidades = unidades_do_grupo(35, 2025, HOJE)
    movimento = [u for u in unidades if u.tipo_valor == "period_change"]
    saldo = [u for u in unidades if u.tipo_valor == "beginning_balance"]
    assert len(movimento) == 12 * 8
    assert len(saldo) == 8
    assert {u.mes for u in saldo} == {1}
    assert len({u.chave for u in unidades}) == len(unidades)
    # ano corrente: só os meses encerrados; ano futuro: nada
    assert {u.mes for u in unidades_do_grupo(35, 2026, HOJE)} == set(range(1, 12))
    assert unidades_do_grupo(35, 2027, HOJE) == []


def test_carga_completa_grava_cada_linha_uma_vez(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    resultado = _rodar(api, cliente, tmp_path, _entes(ENTE_A, ENTE_B))

    assert resultado.motivo_da_parada == "concluido"
    assert resultado.ok
    assert resultado.grupos_concluidos == 4
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado(
        [ENTE_A, ENTE_B], [2024, 2025]
    )
    # cada unidade foi pedida uma vez: 2 entes x 2 anos x (96 + 8) unidades
    assert (
        sum(
            api.contar(e)
            for e in ("msc_patrimonial", "msc_orcamentaria", "msc_controle")
        )
        == 4 * 104
    )
    # jornais apagados e checkpoint com os quatro grupos
    assert list((tmp_path / ".backfill" / "msc").glob("*.jsonl")) == []
    checkpoint = Checkpoint(tmp_path / ".backfill" / "msc.json")
    checkpoint.carregar()
    assert checkpoint.completed == {
        f"{e}:{a}" for e in (ENTE_A, ENTE_B) for a in (2024, 2025)
    }


def test_movimento_e_saldo_inicial_vao_para_brutos_separados(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    nomes = sorted(
        p.name.split("@")[0] for p in (tmp_path / "msc-movimento").glob("*.jsonl.gz")
    )
    assert nomes == ["msc-movimento_2024_11", "msc-movimento_2025_11"]
    saldos = linhas_do_bruto(tmp_path, ("msc-saldo-inicial",))
    assert saldos and all(
        json.loads(k)["tipo_valor"] == "beginning_balance" for k in saldos
    )
    assert all(json.loads(k)["mes_referencia"] == 1 for k in saldos)


def test_interrupcao_no_meio_e_retomada_nao_repete_nem_duplica(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    parada = Parada()
    vistos = []

    def pedir_parada(endpoint: str, params: dict[str, str]) -> None:
        if endpoint.startswith("msc_"):
            vistos.append(params)
            if len(vistos) == 150:  # no meio do segundo grupo
                parada.pedir()

    api.ao_receber = pedir_parada
    primeira = _rodar(api, cliente, tmp_path, _entes(ENTE_A, ENTE_B), parada)
    assert primeira.motivo_da_parada == "sinal"
    assert primeira.grupos_concluidos == 1  # 2024 do primeiro ente
    assert list((tmp_path / ".backfill" / "msc").glob("*.jsonl"))  # jornal do 2025
    assert len(list((tmp_path / "msc-movimento").glob("*.jsonl.gz"))) == 1

    api.ao_receber = None
    antes = len(vistos)
    segunda = _rodar(api, cliente, tmp_path, _entes(ENTE_A, ENTE_B))
    assert segunda.motivo_da_parada == "concluido"
    assert segunda.unidades_ja_feitas > 0
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado(
        [ENTE_A, ENTE_B], [2024, 2025]
    )
    pedidos = [
        (e, tuple(sorted(p.items()))) for e, p in api.pedidos if e.startswith("msc_")
    ]
    # nenhuma unidade foi pedida duas vezes
    assert len(pedidos) == len(set(pedidos)) == 4 * 104
    assert antes == 150


def test_linha_incompleta_no_fim_do_jornal_e_cortada_na_retomada(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    parada = Parada()
    contador = {"n": 0}

    def parar_cedo(endpoint: str, params: dict[str, str]) -> None:
        contador["n"] += 1
        if contador["n"] == 40:
            parada.pedir()

    api.ao_receber = parar_cedo
    _rodar(api, cliente, tmp_path, _entes(ENTE_A), parada)
    jornal = tmp_path / ".backfill" / "msc" / f"{ENTE_A}_2024.jsonl"
    inteiro = jornal.read_bytes()
    jornal.write_bytes(
        inteiro + b'{"u":"11:2024:9:1:period_change","rows":[{"val'
    )  # morte no meio

    api.ao_receber = None
    _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado([ENTE_A], [2024, 2025])


def test_jornal_ignora_o_que_vem_depois_de_um_registro_invalido(tmp_path: Path) -> None:
    jornal = Jornal(tmp_path / "j.jsonl")
    jornal.acrescentar("1:2024:1:1:period_change", [{"a": 1}])
    jornal.acrescentar("1:2024:1:2:period_change", [])
    with open(jornal.path, "ab") as fh:
        fh.write(b"lixo sem fim")
    assert jornal.reparar() == len(b"lixo sem fim")
    assert jornal.concluidas() == {
        "1:2024:1:1:period_change": 1,
        "1:2024:1:2:period_change": 0,
    }


def test_unidade_vazia_recente_volta_a_ser_consultada_e_a_antiga_nao() -> None:
    recente = Unidade(35, 2026, 10, 5)
    antiga = Unidade(35, 2025, 3, 5)
    assert not unidade_final(recente, 0, HOJE)
    assert unidade_final(recente, 7, HOJE)
    assert unidade_final(antiga, 0, HOJE)


def test_ano_corrente_nao_fecha_e_a_unidade_vazia_vira_linha_na_retomada(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    """Mês recém-fechado vazio é refeito depois; a linha nova substitui a vazia."""
    entregue = {"sim": False}

    def gerador(params: dict[str, str]):
        from .conftest import linhas_msc

        if params["me_referencia"] == "11" and not entregue["sim"]:
            return []
        return linhas_msc(params)

    for endpoint in ("msc_patrimonial", "msc_orcamentaria", "msc_controle"):
        api.geradores[endpoint] = gerador
    kw = {"ano_inicio": 2026, "ano_fim": 2026}
    entes = _entes(ENTE_A)
    dia = dt.datetime(2026, 12, 9, 12, tzinfo=dt.UTC)
    primeira = executar_msc(
        SiconfiApi(cliente, api.url),
        tmp_path,
        entes,
        parada=Parada(),
        hoje=HOJE,
        relogio=lambda: dia,
        **kw,
    )
    assert primeira.grupos_abertos == 1 and primeira.grupos_concluidos == 0
    assert not any(
        json.loads(k)["mes_referencia"] == 11
        for k in linhas_do_bruto(tmp_path, ("msc-movimento",))
    )
    entregue["sim"] = True
    api.pedidos.clear()
    segunda = executar_msc(
        SiconfiApi(cliente, api.url),
        tmp_path,
        entes,
        parada=Parada(),
        hoje=HOJE,
        relogio=lambda: dia + dt.timedelta(days=1),  # passou o intervalo de reconsulta
        **kw,
    )
    # só as 8 unidades de novembro voltaram a ser pedidas
    assert len(api.pedidos) == 8
    assert segunda.grupos_abertos == 1
    linhas = linhas_do_bruto(tmp_path, ("msc-movimento",))
    assert sum(1 for k in linhas if json.loads(k)["mes_referencia"] == 11) > 0
    esperado = Counter(canonico(r) for r in mscs_esperadas([ENTE_A], [2026], 2026, 12))
    assert linhas == Counter(
        k
        for k, v in esperado.items()
        for _ in range(v)
        if json.loads(k)["tipo_valor"] == "period_change"
    )


def test_reiniciar_ignora_o_checkpoint(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    api.pedidos.clear()
    _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    assert api.pedidos == []  # tudo no checkpoint
    _rodar(api, cliente, tmp_path, _entes(ENTE_A), reiniciar=True)
    assert len(api.pedidos) == 2 * 104
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado([ENTE_A], [2024, 2025])


def test_falha_de_consulta_nao_perde_o_que_foi_feito(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    # a 30ª consulta e as retentativas do cliente (3 tentativas) dão 502
    contador = {"n": 0}

    def quebrar(endpoint: str, params: dict[str, str]) -> None:
        contador["n"] += 1
        if contador["n"] == 30:
            for e in ("msc_patrimonial", "msc_orcamentaria", "msc_controle"):
                api.falhas[e] = [502] * 3

    api.ao_receber = quebrar
    primeira = _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    assert not primeira.ok
    assert f"{ENTE_A}:2024" in primeira.falhas
    api.ao_receber = None
    api.falhas.clear()
    segunda = _rodar(api, cliente, tmp_path, _entes(ENTE_A))
    assert segunda.ok
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado([ENTE_A], [2024, 2025])


def test_fonte_fora_do_ar_para_depois_de_falhas_seguidas(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    for endpoint in ("msc_patrimonial", "msc_orcamentaria", "msc_controle"):
        api.falhas[endpoint] = [502] * 10_000
    entes = _entes(ENTE_A, ENTE_B, 12, 13, 14, 15, 16)
    with pytest.raises(FonteIndisponivel):
        _rodar(api, cliente, tmp_path, entes)
    assert len(api.pedidos) <= FALHAS_SEGUIDAS_MAXIMAS * 3 + 3  # 3 tentativas por grupo


def test_prazo_vencido_para_antes_de_consultar(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    passado = dt.datetime.now().astimezone() - dt.timedelta(minutes=1)
    resultado = _rodar(api, cliente, tmp_path, _entes(ENTE_A), Parada(passado))
    assert resultado.motivo_da_parada == "prazo"
    assert api.pedidos == []


def test_prazo_de_escolhe_o_mais_cedo() -> None:
    agora = dt.datetime(2026, 12, 9, 22, 0).astimezone()
    assert prazo_de(agora=agora) is None
    assert prazo_de(ate="23:30", agora=agora) == agora.replace(hour=23, minute=30)
    # horário já passado vale para o dia seguinte
    assert prazo_de(ate="06:00", agora=agora) == agora.replace(day=10, hour=6, minute=0)
    assert prazo_de(ate="23:30", max_minutos=20, agora=agora) == agora + dt.timedelta(
        minutes=20
    )
    with pytest.raises(ValueError):
        prazo_de(ate="25h", agora=agora)
    with pytest.raises(ValueError):
        prazo_de(max_minutos=0, agora=agora)


def test_ordem_dos_entes_estados_e_capitais_primeiro_depois_por_populacao() -> None:
    ordem = ordem_do_backfill(entes_de(entes_falsos()))
    assert len(ordem) == 60
    primeiros = ordem[:54]
    assert all(e.estadual or e.capital for e in primeiros)
    resto = ordem[54:]
    assert [e.populacao for e in resto] == sorted(
        (e.populacao for e in resto), reverse=True
    )


def test_dois_backfills_no_mesmo_diretorio_nao_correm_juntos(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    from quantilica.core.exceptions import FetchError

    from siconfi_fetcher.backfill import trava

    with trava(tmp_path), pytest.raises(FetchError):
        _rodar(api, cliente, tmp_path, _entes(ENTE_A))


def test_consultas_em_paralelo_gravam_o_mesmo_que_em_sequencia(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    resultado = _rodar(
        api,
        cliente,
        tmp_path,
        _entes(ENTE_A, ENTE_B),
        workers=3,
        api_factory=lambda: SiconfiApi(cliente, api.url),
    )
    assert resultado.ok and resultado.grupos_concluidos == 4
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado(
        [ENTE_A, ENTE_B], [2024, 2025]
    )
    pedidos = [
        (e, tuple(sorted(p.items()))) for e, p in api.pedidos if e.startswith("msc_")
    ]
    assert len(pedidos) == len(set(pedidos)) == 4 * 104


def test_falha_em_paralelo_guarda_o_que_terminou_e_a_retomada_completa(
    api: Api, cliente: HttpClient, tmp_path: Path
) -> None:
    registrar_msc(api)
    contador = {"n": 0}

    def quebrar(endpoint: str, params: dict[str, str]) -> None:
        contador["n"] += 1
        if contador["n"] == 20:
            for e in ("msc_patrimonial", "msc_orcamentaria", "msc_controle"):
                api.falhas[e] = [502] * 30

    api.ao_receber = quebrar
    kw = {"workers": 3, "api_factory": lambda: SiconfiApi(cliente, api.url)}
    primeira = _rodar(api, cliente, tmp_path, _entes(ENTE_A), **kw)
    assert not primeira.ok
    assert (
        primeira.unidades > 0
    )  # o que terminou antes e durante a falha ficou no jornal
    api.ao_receber = None
    api.falhas.clear()
    segunda = _rodar(api, cliente, tmp_path, _entes(ENTE_A), **kw)
    assert segunda.ok
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado([ENTE_A], [2024, 2025])
