"""Fatos da API do SICONFI e do catálogo do pacote.

A fonte é a API ORDS do Tesouro Nacional
(``https://apidatalake.tesouro.gov.br/ords/siconfi/tt/``). Ela documenta o limite
de uma requisição por segundo e de 5.000 itens por página (``hasMore`` e
``offset``).
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass

__all__ = [
    "API_HOST",
    "API_URL",
    "ANO_INICIO",
    "ESCOPO_ESTADOS_CAPITAIS",
    "MSC_ANO_INICIO",
    "MSC_CLASSES",
    "MSC_ENDPOINTS",
    "PAGINA",
    "PODERES_ESTADUAIS",
    "PODERES_MUNICIPAIS",
    "SOURCE_ID",
    "Familia",
    "api_url",
    "ano_corrente",
    "hoje_utc",
]

SOURCE_ID = "siconfi"
API_HOST = "apidatalake.tesouro.gov.br"
API_URL = f"https://{API_HOST}/ords/siconfi/tt"
URL_ENV = "SICONFI_API_URL"
"""Variável que troca a base da API (servidor falso dos testes e do ensaio)."""

PAGINA = 5000
"""Itens por página que a API entrega (``limit``)."""

ESCOPO_ESTADOS_CAPITAIS = "estados-capitais"
"""Slug do arquivo bruto da fase 1: estados, DF e capitais (54 entes)."""

#: primeiro exercício com dado na API, por dataset (conferido em 09/12/2026).
ANO_INICIO: dict[str, int] = {
    "extrato-entregas": 2013,
    "dca": 2013,
    "rreo": 2015,
    "rgf": 2015,
}
MSC_ANO_INICIO = 2019

PODERES_ESTADUAIS = ("E", "L", "J", "M", "D")
"""Poderes e órgãos do RGF de estado e DF: Executivo, Legislativo, Judiciário,
Ministério Público e Defensoria."""
PODERES_MUNICIPAIS = ("E", "L")
"""Município só tem Executivo e Legislativo."""

MSC_ENDPOINTS: dict[str, tuple[int, ...]] = {
    "msc_patrimonial": (1, 2, 3, 4),
    "msc_orcamentaria": (5, 6),
    "msc_controle": (7, 8),
}
MSC_CLASSES: tuple[int, ...] = tuple(
    c for classes in MSC_ENDPOINTS.values() for c in classes
)
MSC_TIPO_MATRIZ = "MSCC"
"""Matriz de saldos contábeis mensal (a de encerramento, ``MSCE``, não é coletada)."""


@dataclass(frozen=True)
class Familia:
    """Um dataset do pacote (grupo == pasta do bruto == dataset do lake)."""

    dataset_id: str
    titulo: str
    endpoint: str
    ano_inicio: int | None
    periodos: tuple[int, ...] = ()
    rotulo_periodo: str = ""
    """Prefixo do período no nome do arquivo (``bim`` no RREO, ``quad`` no RGF)."""
    coletado: bool = True
    """Entra no ``sync`` padrão (a MSC só sai pelo ``backfill``)."""


FAMILIAS: tuple[Familia, ...] = (
    Familia("entes", "Entes da Federação", "entes", None),
    Familia(
        "extrato-entregas",
        "Extrato de entregas dos entes",
        "extrato_entregas",
        ANO_INICIO["extrato-entregas"],
    ),
    Familia("dca", "Declaração de Contas Anuais (DCA)", "dca", ANO_INICIO["dca"]),
    Familia(
        "rreo",
        "Relatório Resumido da Execução Orçamentária (RREO)",
        "rreo",
        ANO_INICIO["rreo"],
        periodos=(1, 2, 3, 4, 5, 6),
        rotulo_periodo="bim",
    ),
    Familia(
        "rgf",
        "Relatório de Gestão Fiscal (RGF)",
        "rgf",
        ANO_INICIO["rgf"],
        periodos=(1, 2, 3),
        rotulo_periodo="quad",
    ),
    Familia(
        "msc-movimento",
        "Matriz de Saldos Contábeis: movimento do mês",
        "msc_*",
        MSC_ANO_INICIO,
        coletado=False,
    ),
    Familia(
        "msc-saldo-inicial",
        "Matriz de Saldos Contábeis: saldo inicial de janeiro",
        "msc_*",
        MSC_ANO_INICIO,
        coletado=False,
    ),
)


def api_url() -> str:
    """Base da API (a de produção, ou a de ``SICONFI_API_URL``)."""
    return os.environ.get(URL_ENV, "").strip().rstrip("/") or API_URL


def hoje_utc() -> dt.date:
    """A data de hoje no relógio do ``sync`` (UTC, o de ``SiconfiFetcherApp.agora``).

    O catálogo e o ``sync`` precisam concordar sobre qual é o dia: entre 21h e 24h
    (horário de Brasília) de 31/12 a data local ainda é 31/12 e a UTC já é 01/01.
    """
    return dt.datetime.now(dt.UTC).date()


def ano_corrente(hoje: dt.date | None = None) -> int:
    """Ano de ``hoje`` (por padrão, o do relógio UTC do ``sync``)."""
    return (hoje or hoje_utc()).year
