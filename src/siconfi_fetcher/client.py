"""Cliente da API ORDS do SICONFI: política do host, URLs e paginação.

O host documenta o limite de **uma requisição por segundo**. A política P1 do
core espaça o início das requisições em 1 s, limita as em voo e, se vier um 429
(inclusive com corpo HTML), pausa o host inteiro. Não liga o disjuntor
(``breaker_threshold``): ele ainda não teve a segunda revisão.

A latência é de 2 a 105 s por chamada, e conexões caem e 502 aparecem em poucas
dezenas de chamadas; as tentativas e o ``backoff`` ficam com o cliente do SDK
(5 tentativas, 180 s de limite por padrão).

A API devolve 200 com ``items`` vazio quando falta parâmetro ou quando não há
dado: só uma resposta que nem tem a lista ``items`` é erro.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any
from urllib.parse import quote, urlsplit

from quantilica.core.exceptions import FetchError
from quantilica.core.http import HostPolicy, HttpClient, resolve_verify_from_env

from .constants import API_HOST, PAGINA, api_url

__all__ = ["SiconfiApi", "consulta_url", "host_policy", "siconfi_client"]

INTERVALO = 1.0
"""Segundos entre requisições ao host (o limite documentado)."""
MAX_CONCORRENCIA = 4
"""Requisições em voo ao mesmo tempo: o ritmo é de uma por segundo, mas cada uma
leva de 2 a 105 s; sem sobrepor, o ritmo real cairia para 1/latência."""
PAUSA_429 = 30.0
PAUSA_MAXIMA = 300.0
MAX_PAGINAS = 2000
"""Trava contra uma paginação que não termina."""


def host_policy(*, intervalo: float = INTERVALO) -> HostPolicy:
    """Uma requisição por segundo, até quatro em voo, pausa do host num 429."""
    return HostPolicy(
        min_interval=intervalo,
        max_concurrency=MAX_CONCORRENCIA,
        burst=1,
        backoff_base=PAUSA_429,
        backoff_max=PAUSA_MAXIMA,
    )


def siconfi_client() -> HttpClient:
    """O ``default_client()`` do SDK com a política do host do SICONFI."""
    try:
        from quantilica.cli.sdk import default_client
    except ImportError:  # CLI autônoma, sem o host instalado
        client = HttpClient(verify=resolve_verify_from_env(), emulate_browser=True)
    else:
        client = default_client()
    client.host_policies = {API_HOST: host_policy(), **client.host_policies}
    return client


def consulta_url(base: str, endpoint: str, params: Mapping[str, Any]) -> str:
    """URL de uma consulta, com o espaço como ``%20``.

    O ``params=`` do cliente HTTP escreve espaço como ``+``, que o servidor trata
    como outro valor (``RREO+Simplificado`` devolve vazio, sem erro). Aqui os
    valores saem em percent-encoding, na ordem dada.
    """
    query = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items())
    url = f"{base.rstrip('/')}/{endpoint}"
    return f"{url}?{query}" if query else url


class SiconfiApi:
    """Consultas paginadas à API do SICONFI."""

    def __init__(self, client: HttpClient, base_url: str | None = None) -> None:
        self.client = client
        self.base_url = (base_url or api_url()).rstrip("/")

    @property
    def host(self) -> str:
        """Host da base (para a política de ritmo)."""
        return (urlsplit(self.base_url).hostname or "").lower()

    def url(self, endpoint: str, params: Mapping[str, Any] | None = None) -> str:
        """URL de uma consulta."""
        return consulta_url(self.base_url, endpoint, params or {})

    def _pagina(self, url: str) -> dict[str, Any]:
        try:
            payload = self.client.get_json(url)
        except ValueError as exc:  # corpo que não é JSON (200 com HTML, por exemplo)
            raise FetchError(f"resposta de {url} não é JSON: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise FetchError(f"resposta de {url} sem a lista 'items'")
        return payload

    def paginas(
        self, endpoint: str, params: Mapping[str, Any] | None = None
    ) -> Iterator[list[dict[str, Any]]]:
        """As páginas de uma consulta, seguindo ``hasMore`` e ``offset``.

        Raises:
            FetchError: Resposta sem ``items``, ``hasMore`` com página vazia ou
                paginação além de :data:`MAX_PAGINAS`.
        """
        base = dict(params or {})
        offset = 0
        for _ in range(MAX_PAGINAS):
            consulta = dict(base)
            if offset:
                consulta["offset"] = offset
                consulta["limit"] = PAGINA
            payload = self._pagina(self.url(endpoint, consulta))
            items: list[dict[str, Any]] = payload["items"]
            yield items
            if not payload.get("hasMore"):
                return
            if not items:
                raise FetchError(
                    f"{endpoint}: hasMore com página vazia (offset {offset})"
                )
            offset += len(items)
        raise FetchError(f"{endpoint}: mais de {MAX_PAGINAS} páginas")

    def linhas(
        self, endpoint: str, params: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Todas as linhas de uma consulta."""
        rows: list[dict[str, Any]] = []
        for pagina in self.paginas(endpoint, params):
            rows.extend(pagina)
        return rows
