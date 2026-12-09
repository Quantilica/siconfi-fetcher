"""O que pedir à API: entes, consultas de cada dataset e a coleta de uma entrada."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from quantilica.core.exceptions import FetchError

from .client import SiconfiApi
from .constants import (
    MSC_ENDPOINTS,
    MSC_TIPO_MATRIZ,
    PODERES_ESTADUAIS,
    PODERES_MUNICIPAIS,
)

__all__ = [
    "Consulta",
    "Ente",
    "consultas_da_entrada",
    "consulta_msc",
    "coletar",
    "entes_de",
    "escopo_fase1",
    "estados_e_capitais",
    "ordem_do_backfill",
]


@dataclass(frozen=True)
class Ente:
    """Um ente da Federação, como a API de ``entes`` o devolve."""

    cod_ibge: int
    nome: str
    esfera: str
    capital: bool
    populacao: int
    uf: str | None = None

    @property
    def estadual(self) -> bool:
        """Estado ou Distrito Federal."""
        return self.esfera in ("E", "D")


def entes_de(rows: Iterable[dict[str, Any]]) -> list[Ente]:
    """Os entes de uma resposta de ``entes`` (``capital`` vem como ``'1  '``)."""
    entes: list[Ente] = []
    for r in rows:
        entes.append(
            Ente(
                cod_ibge=int(r["cod_ibge"]),
                nome=str(r.get("ente") or ""),
                esfera=str(r.get("esfera") or "").strip(),
                capital=str(r.get("capital") or "").strip() == "1",
                populacao=int(r.get("populacao") or 0),
                uf=r.get("uf"),
            )
        )
    return entes


def estados_e_capitais(entes: Iterable[Ente]) -> list[Ente]:
    """Os 54 entes da fase 1: 26 estados, o DF e as 27 capitais (Brasília inclusa)."""
    return sorted(
        (e for e in entes if e.estadual or (e.esfera == "M" and e.capital)),
        key=lambda e: e.cod_ibge,
    )


def ordem_do_backfill(entes: Iterable[Ente]) -> list[Ente]:
    """Estados, DF e capitais primeiro; depois o resto por população decrescente."""
    todos = list(entes)
    primeiros = estados_e_capitais(todos)
    codigos = {e.cod_ibge for e in primeiros}
    resto = sorted(
        (e for e in todos if e.cod_ibge not in codigos),
        key=lambda e: (-e.populacao, e.cod_ibge),
    )
    return [*primeiros, *resto]


@dataclass(frozen=True)
class Consulta:
    """Uma consulta à API (o endpoint e os parâmetros, na ordem em que saem)."""

    endpoint: str
    params: dict[str, Any] = field(default_factory=dict)


def _poderes(ente: Ente) -> tuple[str, ...]:
    return PODERES_MUNICIPAIS if ente.esfera == "M" else PODERES_ESTADUAIS


def consultas_da_entrada(
    dataset: str,
    entes: Sequence[Ente],
    *,
    ano: int | None = None,
    periodo: int | None = None,
) -> list[Consulta]:
    """As consultas de uma entrada do catálogo para os ``entes`` dados."""
    if dataset == "entes":
        return [Consulta("entes")]
    if ano is None:
        raise ValueError(f"{dataset}: faltou o ano")
    if dataset == "extrato-entregas":
        return [
            Consulta("extrato_entregas", {"id_ente": e.cod_ibge, "an_referencia": ano})
            for e in entes
        ]
    if dataset == "dca":
        return [
            Consulta("dca", {"an_exercicio": ano, "id_ente": e.cod_ibge}) for e in entes
        ]
    if periodo is None:
        raise ValueError(f"{dataset}: faltou o período")
    if dataset == "rreo":
        return [
            Consulta(
                "rreo",
                {
                    "an_exercicio": ano,
                    "nr_periodo": periodo,
                    "co_tipo_demonstrativo": "RREO",
                    "id_ente": e.cod_ibge,
                },
            )
            for e in entes
        ]
    if dataset == "rgf":
        return [
            Consulta(
                "rgf",
                {
                    "an_exercicio": ano,
                    "in_periodicidade": "Q",
                    "nr_periodo": periodo,
                    "co_tipo_demonstrativo": "RGF",
                    "co_poder": poder,
                    "id_ente": e.cod_ibge,
                },
            )
            for e in entes
            for poder in _poderes(e)
        ]
    raise ValueError(f"dataset sem consulta direta: {dataset}")


def endpoint_da_classe(classe: int) -> str:
    """O endpoint da MSC que serve a ``classe`` de conta."""
    for endpoint, classes in MSC_ENDPOINTS.items():
        if classe in classes:
            return endpoint
    raise ValueError(f"classe de conta fora de 1 a 8: {classe}")


def consulta_msc(
    ente: int, ano: int, mes: int, classe: int, tipo_valor: str = "period_change"
) -> Consulta:
    """A consulta da MSC de um (ente, ano, mês, classe) para um tipo de valor.

    Todos os parâmetros são obrigatórios: sem algum deles a API responde 200 com
    ``items`` vazio.
    """
    return Consulta(
        endpoint_da_classe(classe),
        {
            "id_ente": ente,
            "an_referencia": ano,
            "me_referencia": mes,
            "co_tipo_matriz": MSC_TIPO_MATRIZ,
            "classe_conta": classe,
            "id_tv": tipo_valor,
        },
    )


def coletar(
    api: SiconfiApi,
    consultas: Iterable[Consulta],
    *,
    antes_de_cada: Callable[[], None] | None = None,
) -> list[dict[str, Any]]:
    """As linhas de todas as ``consultas``, em sequência.

    ``antes_de_cada`` roda antes de cada consulta (ponto de parada de quem chama).
    """
    rows: list[dict[str, Any]] = []
    for consulta in consultas:
        if antes_de_cada is not None:
            antes_de_cada()
        rows.extend(api.linhas(consulta.endpoint, consulta.params))
    return rows


MINIMO_ESCOPO = 54
"""Estados, DF e capitais: menos que isto é resposta de ``entes`` truncada."""


def escopo_fase1(entes: Sequence[Ente]) -> list[Ente]:
    """Os entes da fase 1; recusa a lista que não os traz inteiros."""
    escopo = estados_e_capitais(entes)
    if len(escopo) < MINIMO_ESCOPO:
        raise FetchError(
            f"a lista de entes traz só {len(escopo)} dos {MINIMO_ESCOPO} estados, "
            "DF e capitais; recusada"
        )
    return escopo
