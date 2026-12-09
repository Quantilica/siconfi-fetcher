"""Cliente da API: política do host, URLs e paginação."""

from __future__ import annotations

import time

import pytest
from quantilica.core.exceptions import FetchError
from quantilica.core.http import HostPolicy, HttpClient

from siconfi_fetcher.client import SiconfiApi, consulta_url, host_policy, siconfi_client
from siconfi_fetcher.constants import API_HOST

from .conftest import Api


def test_politica_do_host_e_uma_requisicao_por_segundo_sem_disjuntor() -> None:
    cliente = siconfi_client()
    politica = cliente.host_policies[API_HOST]
    assert politica.min_interval == 1.0
    assert politica.max_concurrency == 4  # o ritmo é 1/s; a latência é que sobrepõe
    assert politica.burst == 1
    assert politica.backoff_base is not None  # um 429 pausa o host inteiro
    assert politica.breaker_threshold == 0  # o disjuntor não teve segunda revisão
    assert host_policy().breaker_threshold == 0


def test_espaco_sai_como_percent20_e_nunca_como_mais() -> None:
    url = consulta_url(
        "https://x/ords/siconfi/tt/",
        "rreo",
        {"co_tipo_demonstrativo": "RREO Simplificado", "id_ente": 35},
    )
    assert (
        url
        == "https://x/ords/siconfi/tt/rreo?co_tipo_demonstrativo=RREO%20Simplificado&id_ente=35"
    )
    assert "+" not in url


def test_paginacao_segue_hasmore_e_offset(api: Api, cliente: HttpClient) -> None:
    linhas = [{"i": i} for i in range(7)]
    api.geradores["dca"] = lambda _p: linhas
    api.pagina = 3
    resposta = SiconfiApi(cliente, api.url).linhas("dca", {"id_ente": 35})
    assert resposta == linhas
    assert [p.get("offset") for e, p in api.pedidos if e == "dca"] == [None, "3", "6"]


def test_consulta_sem_dados_e_vazia_e_nao_e_erro(api: Api, cliente: HttpClient) -> None:
    assert SiconfiApi(cliente, api.url).linhas("dca", {"id_ente": 35}) == []


def test_resposta_sem_items_e_erro(api: Api, cliente: HttpClient) -> None:
    api.geradores["dca"] = lambda _p: []
    api.entes = []  # nada
    api_cliente = SiconfiApi(cliente, api.url)
    # um corpo que não é a lista de items
    original = api_cliente.client.get_json
    api_cliente.client.get_json = lambda *a, **k: {"hasMore": False}  # type: ignore[method-assign]
    with pytest.raises(FetchError, match="items"):
        api_cliente.linhas("dca")
    api_cliente.client.get_json = original  # type: ignore[method-assign]


def test_502_e_tentado_de_novo(api: Api, cliente: HttpClient) -> None:
    api.geradores["dca"] = lambda _p: [{"a": 1}]
    api.falhas["dca"] = [502, 502]
    assert SiconfiApi(cliente, api.url).linhas("dca") == [{"a": 1}]
    assert api.contar("dca") == 3


def test_429_em_html_pausa_o_host_e_depois_segue(api: Api) -> None:
    api.geradores["dca"] = lambda _p: [{"a": 1}]
    api.falhas["dca"] = [429, 429]
    politica = HostPolicy(
        min_interval=0.0, max_concurrency=1, backoff_base=0.1, backoff_max=0.5
    )
    with HttpClient(
        timeout=10,
        attempts=5,
        retry_base_delay=0.01,
        emulate_browser=True,
        host_policies={"127.0.0.1": politica},
    ) as cliente:
        inicio = time.monotonic()
        linhas = SiconfiApi(cliente, api.url).linhas("dca")
    assert linhas == [{"a": 1}]
    assert api.contar("dca") == 3
    assert time.monotonic() - inicio >= 0.1  # a pausa do host, não uma rajada
