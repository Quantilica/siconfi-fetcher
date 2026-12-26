"""Catálogo do SICONFI: um grupo por dataset, uma entrada por período.

Cada dataset é um grupo e a entrada de cada período leva ``group == dataset_id``: é o
nome da pasta do bruto e o ``dataset_id`` do manifesto.

O catálogo mostra tudo o que o pacote publica, com o baixável marcado (``download`` e
``download_note``):

* conjunto padrão (``download: True``): ``entes``, ``extrato-entregas``, ``dca``,
  ``rreo`` e ``rgf`` de estados, DF e capitais (54 entes, ``slug``
  ``estados-capitais``);
* ``msc-movimento`` e ``msc-saldo-inicial`` (``download: False``): saem só pelo
  ``backfill --msc``, que pede dezenas de milhares de consultas por dia de coleta.
  Os arquivos reais são por ente (``msc-movimento_2025_3550308``); o catálogo lista um
  por ano.

Apelidos: ``padrao`` (os cinco da fase 1) e ``msc`` (os dois da MSC).
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from .client import consulta_url
from .constants import ESCOPO_ESTADOS_CAPITAIS, FAMILIAS, Familia, api_url, hoje_utc

__all__ = [
    "GROUPS",
    "GROUP_ALIASES",
    "NOTA_MSC",
    "PADRAO",
    "a_publicar",
    "entries_for",
    "list_datasets",
]

NOTA_MSC = "só pelo `siconfi backfill --msc` (carga longa, com checkpoint)"
PADRAO = [f.dataset_id for f in FAMILIAS if f.coletado]

GROUPS: dict[str, dict[str, Any]] = {
    f.dataset_id: {"name": f.titulo, "entries": []} for f in FAMILIAS
}
GROUP_ALIASES: dict[str, list[str]] = {
    "padrao": PADRAO,
    "msc": ["msc-movimento", "msc-saldo-inicial"],
}


PRAZO_RELATORIO_DIAS = 30
"""Prazo legal (LRF) do RREO e do RGF: 30 dias depois de fechado o bimestre ou o
quadrimestre. A fonte confirma: em 2025 as primeiras entregas do 6º bimestre e do 3º
quadrimestre entraram em 27 e 30 de janeiro de 2026."""
PRAZO_DCA = (4, 30)
"""A DCA de um exercício vence em 30 de abril do ano seguinte (as primeiras entregas
de 2025 entraram em 17 de abril de 2026)."""
FOLGA_DE_PUBLICACAO_DIAS = 30
"""Depois do prazo, a fonte ainda recebe entrega atrasada (parte do 6º bimestre de
2025 só chegou em maio). Durante a folga, zero linhas ainda é "não publicou"; passada
a folga, é erro."""


def a_publicar(dataset_id: str, ano: int, periodo: int | None, hoje: dt.date) -> bool:
    """O período pode ainda não estar na fonte (zero linhas não é falha).

    Vale para o ano corrente inteiro e, para o ano que acabou de fechar, até o prazo
    legal do período mais a folga: o 6º bimestre e o 3º quadrimestre de 2026 só
    aparecem em fins de janeiro de 2027 e a DCA de 2026, em abril de 2027.
    """
    if ano >= hoje.year:
        return True
    familia = next((f for f in FAMILIAS if f.dataset_id == dataset_id), None)
    if familia is None or not familia.coletado:
        return False
    if not familia.periodos:
        # a DCA tem prazo; o extrato de entregas de um exercício encerrado já tem linhas
        if dataset_id != "dca":
            return False
        prazo = dt.date(ano + 1, *PRAZO_DCA)
    elif periodo is None:
        return False
    else:
        meses = 12 // len(familia.periodos)
        mes_final = periodo * meses
        fim = dt.date(ano, mes_final, calendar.monthrange(ano, mes_final)[1])
        prazo = fim + dt.timedelta(days=PRAZO_RELATORIO_DIAS)
    return hoje <= prazo + dt.timedelta(days=FOLGA_DE_PUBLICACAO_DIAS)


def periodos_disponiveis(familia: Familia, ano: int, hoje: dt.date) -> list[int]:
    """Períodos do ``ano`` que já fecharam em ``hoje`` (o do ano corrente é parcial)."""
    if ano < hoje.year:
        return list(familia.periodos)
    meses = 12 // len(familia.periodos)  # bimestre: 2 meses; quadrimestre: 4
    return [p for p in familia.periodos if p * meses < hoje.month]


def _entry(
    familia: Familia,
    *,
    ano: int | None = None,
    periodo: int | None = None,
    hoje: dt.date,
) -> dict[str, Any]:
    base = familia.dataset_id
    slug = None
    pendente = False
    params: dict[str, Any] = {}
    nome = familia.titulo
    if ano is not None:
        nome += f" ({ano}"
        nome += f", {periodo}º período)" if periodo else ")"
    if familia.coletado and ano is not None:
        slug = ESCOPO_ESTADOS_CAPITAIS
        if periodo is not None:
            slug = f"{familia.rotulo_periodo}{periodo}-{slug}"
        # o ano corrente e o período que acabou de fechar podem não estar publicados
        pendente = a_publicar(familia.dataset_id, ano, periodo, hoje)
        if familia.dataset_id == "extrato-entregas":
            params = {"an_referencia": ano}
        elif familia.dataset_id == "dca":
            params = {"an_exercicio": ano}
        elif familia.dataset_id == "rreo":
            params = {
                "an_exercicio": ano,
                "nr_periodo": periodo,
                "co_tipo_demonstrativo": "RREO",
            }
        elif familia.dataset_id == "rgf":
            params = {
                "an_exercicio": ano,
                "in_periodicidade": "Q",
                "nr_periodo": periodo,
                "co_tipo_demonstrativo": "RGF",
            }
    sufixo = "" if ano is None else f"_{ano}" + (f"_{slug}" if slug else "")
    endpoint = familia.endpoint if familia.coletado else "msc_patrimonial"
    entry: dict[str, Any] = {
        "id": f"{base}{sufixo}",
        "base_id": base,
        "name": nome,
        "url": consulta_url(api_url(), endpoint, params),
        "ext": "jsonl.gz",
        "group": base,
        "source": "siconfi",
        "download": familia.coletado,
    }
    if ano is not None:
        entry["year"] = ano
    if slug:
        entry["slug"] = slug
    if periodo is not None:
        entry["periodo"] = periodo
    if pendente:
        entry["pending_publication"] = True
    if not familia.coletado:
        entry["download_note"] = NOTA_MSC
    return entry


def entries_for(familia: Familia, hoje: dt.date) -> list[dict[str, Any]]:
    """As entradas de um dataset."""
    if familia.ano_inicio is None:
        return [_entry(familia, hoje=hoje)]
    saida: list[dict[str, Any]] = []
    for ano in range(familia.ano_inicio, hoje.year + 1):
        if familia.periodos and familia.coletado:
            saida.extend(
                _entry(familia, ano=ano, periodo=p, hoje=hoje)
                for p in periodos_disponiveis(familia, ano, hoje)
            )
        else:
            saida.append(_entry(familia, ano=ano, hoje=hoje))
    return saida


def list_datasets(
    group: str | None = None, *, hoje: dt.date | None = None
) -> list[dict[str, Any]]:
    """Entradas de um grupo, de um apelido ou de todos os grupos."""
    hoje = hoje or hoje_utc()
    familias = {f.dataset_id: f for f in FAMILIAS}
    if group is None:
        chaves = list(familias)
    elif group in GROUP_ALIASES:
        chaves = list(GROUP_ALIASES[group])
    elif group in familias:
        chaves = [group]
    else:
        raise ValueError(f"Grupo desconhecido: {group!r}")
    return [e for k in chaves for e in entries_for(familias[k], hoje)]
