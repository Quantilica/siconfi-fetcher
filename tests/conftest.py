"""Pytest configuration and fixtures for siconfi-fetcher.

``api`` sobe um servidor HTTP local que imita a API ORDS do Tesouro: responde
``items``, ``hasMore`` e ``offset`` como ela, devolve 200 com ``items`` vazio quando
não há dado e recusa o que pede o teste (502, 429 em HTML). Nada sai para a rede.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest
from quantilica.core.http import HttpClient

from siconfi_fetcher.constants import MSC_ENDPOINTS

PREFIXO = "/ords/siconfi/tt"
HTML_429 = b"<html><body><h1>429 Too Many Requests</h1></body></html>"

Resposta = list[dict[str, Any]]
Gerador = Callable[[dict[str, str]], Resposta]


def entes_falsos() -> Resposta:
    """54 entes de fase 1 (26 estados, DF, 27 capitais) e 6 municípios menores."""
    entes: Resposta = []
    for i in range(1, 27):
        entes.append(_ente(10 + i, f"Estado {i}", "E", "0  ", 1_000_000 * (30 - i)))
    entes.append(_ente(53, "Distrito Federal", "D", "0  ", 3_000_000))
    for i in range(1, 28):
        entes.append(
            _ente(1_000_000 + i * 1000, f"Capital {i}", "M", "1  ", 900_000 + i)
        )
    for i, pop in enumerate([48_000, 20_000, 9_000, 4_000, 3_500, 12_000]):
        entes.append(_ente(2_000_000 + i * 7, f"Município {i}", "M", "0  ", pop))
    return entes


def _ente(cod: int, nome: str, esfera: str, capital: str, pop: int) -> dict[str, Any]:
    return {
        "cod_ibge": cod,
        "ente": nome,
        "capital": capital,
        "regiao": "SE",
        "uf": "BR" if esfera == "E" else "SP",
        "esfera": esfera,
        "exercicio": 2026,
        "populacao": pop,
        "cnpj": f"{cod:014d}",
    }


def linhas_msc(params: dict[str, str]) -> Resposta:
    """Linhas determinísticas de uma consulta da MSC (1 a 3 por consulta)."""
    ente, ano = int(params["id_ente"]), int(params["an_referencia"])
    mes, classe = int(params["me_referencia"]), int(params["classe_conta"])
    tipo = params["id_tv"]
    quantas = 1 + (ente + mes + classe) % 3
    return [
        {
            "tipo_matriz": params["co_tipo_matriz"],
            "cod_ibge": ente,
            "classe_conta": classe,
            "conta_contabil": f"{classe}{k:04d}0000",
            "exercicio": ano,
            "mes_referencia": mes,
            "valor": round(1000.5 * (k + 1) + mes, 2),
            "natureza_conta": "D" if k % 2 == 0 else "C",
            "tipo_valor": tipo,
        }
        for k in range(quantas)
    ]


@dataclass
class Api:
    """Servidor falso da API do SICONFI."""

    porta: int = 0
    entes: Resposta = field(default_factory=entes_falsos)
    geradores: dict[str, Gerador] = field(default_factory=dict)
    pedidos: list[tuple[str, dict[str, str]]] = field(default_factory=list)
    falhas: dict[str, list[int]] = field(default_factory=dict)
    ao_receber: Callable[[str, dict[str, str]], None] | None = None
    pagina: int = 5000
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.porta}{PREFIXO}"

    def contar(self, endpoint: str) -> int:
        return sum(1 for e, _ in self.pedidos if e == endpoint)

    def responder(self, endpoint: str, params: dict[str, str]) -> Resposta:
        if endpoint == "entes":
            return self.entes
        gerador = self.geradores.get(endpoint)
        if gerador is None:
            return []
        return gerador(params)


def _handler(api: Api) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        wbufsize = 1 << 16  # cabeçalho e corpo num só envio (sem Nagle nem ACK tardio)
        disable_nagle_algorithm = True

        def log_message(self, *args: object) -> None:
            return

        def _enviar(self, status: int, corpo: bytes, tipo: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self) -> None:
            partes = urlsplit(self.path)
            endpoint = partes.path.removeprefix(PREFIXO + "/")
            params = dict(parse_qsl(partes.query, keep_blank_values=True))
            with api.lock:
                api.pedidos.append((endpoint, params))
                fila = api.falhas.get(endpoint)
                status = fila.pop(0) if fila else 200
            if api.ao_receber is not None:
                api.ao_receber(endpoint, params)
            if status == 429:
                self._enviar(429, HTML_429, "text/html")
                return
            if status != 200:
                self._enviar(status, b"{}", "application/json")
                return
            todas = api.responder(endpoint, params)
            offset = int(params.get("offset", 0))
            limite = int(params.get("limit", api.pagina))
            limite = min(limite, api.pagina)
            fatia = todas[offset : offset + limite]
            corpo = json.dumps(
                {
                    "items": fatia,
                    "hasMore": offset + limite < len(todas),
                    "limit": limite,
                    "offset": offset,
                    "count": len(fatia),
                }
            ).encode()
            self._enviar(200, corpo, "application/json")

    return Handler


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[Api]:
    estado = Api()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _handler(estado))
    estado.porta = servidor.server_address[1]
    monkeypatch.setenv("SICONFI_API_URL", estado.url)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    try:
        yield estado
    finally:
        servidor.shutdown()
        servidor.server_close()
        thread.join(timeout=5)


@pytest.fixture
def cliente() -> Iterator[HttpClient]:
    """Cliente do SDK contra o servidor local, sem pausas longas."""
    with HttpClient(
        timeout=10, attempts=3, retry_base_delay=0.01, emulate_browser=True
    ) as c:
        yield c


def mscs_esperadas(
    entes: list[int], anos: list[int], hoje_ano: int, hoje_mes: int
) -> Resposta:
    """Todas as linhas que a carga da MSC deve gravar para os entes e anos dados."""
    import datetime as dt

    from siconfi_fetcher.backfill import unidades_do_grupo

    hoje = dt.date(hoje_ano, hoje_mes, 15)
    saida: Resposta = []
    for ente in entes:
        for ano in anos:
            for u in unidades_do_grupo(ente, ano, hoje):
                saida.extend(
                    linhas_msc(
                        {
                            "id_ente": str(u.ente),
                            "an_referencia": str(u.ano),
                            "me_referencia": str(u.mes),
                            "classe_conta": str(u.classe),
                            "id_tv": u.tipo_valor,
                            "co_tipo_matriz": "MSCC",
                        }
                    )
                )
    return saida


def registrar_msc(api: Api) -> None:
    """Liga os três endpoints da MSC ao gerador determinístico."""
    for endpoint in MSC_ENDPOINTS:
        api.geradores[endpoint] = linhas_msc
