"""Catálogo sem ano final fixo: a virada para 2027 (e 2028) sem editar código.

Passa ``hoje=`` (o catálogo aceita a data) em 31/12/2026, 01/01/2027, 15/01/2027 e
2028 e prova que o ano novo aparece nos datasets anuais, que os períodos do RREO e do
RGF fecham o ano velho inteiro e que o primeiro período novo só entra depois de
fechado. Sem rede.
"""

from __future__ import annotations

import datetime as dt

import pytest

from siconfi_fetcher.catalog import list_datasets
from siconfi_fetcher.constants import FAMILIAS

D = dt.date

_ANUAIS = [f for f in FAMILIAS if f.ano_inicio is not None and not f.periodos]
_PERIODICAS = [
    f for f in FAMILIAS if f.ano_inicio is not None and f.periodos and f.coletado
]


def _anos(grupo: str, hoje: dt.date) -> list[int]:
    return sorted({e["year"] for e in list_datasets(grupo, hoje=hoje)})


@pytest.mark.parametrize("familia", _ANUAIS, ids=lambda f: f.dataset_id)
@pytest.mark.parametrize(
    ("hoje", "ultimo"),
    [
        (D(2026, 12, 31), 2026),
        (D(2027, 1, 1), 2027),
        (D(2027, 1, 15), 2027),
        (D(2028, 2, 1), 2028),
    ],
)
def test_dataset_anual_vai_ate_o_ano_corrente(familia, hoje, ultimo) -> None:
    assert familia.ano_inicio is not None
    assert _anos(familia.dataset_id, hoje) == list(
        range(familia.ano_inicio, ultimo + 1)
    )


@pytest.mark.parametrize("grupo", ["dca", "extrato-entregas"])
def test_ano_novo_dos_datasets_anuais_e_pendente(grupo: str) -> None:
    entradas = {e["year"]: e for e in list_datasets(grupo, hoje=D(2027, 1, 15))}
    assert entradas[2027]["pending_publication"] is True
    assert entradas[2027]["id"].startswith(f"{grupo}_2027_")
    assert "pending_publication" not in entradas[2025]


def test_entes_nao_depende_do_ano() -> None:
    for hoje in (D(2026, 12, 31), D(2027, 1, 15), D(2028, 2, 1)):
        assert [e["id"] for e in list_datasets("entes", hoje=hoje)] == ["entes"]


@pytest.mark.parametrize("familia", _PERIODICAS, ids=lambda f: f.dataset_id)
def test_periodos_do_ano_velho_fecham_na_virada(familia) -> None:
    def periodos(hoje: dt.date, ano: int) -> list[int]:
        return [
            e["periodo"]
            for e in list_datasets(familia.dataset_id, hoje=hoje)
            if e["year"] == ano
        ]

    todos = list(familia.periodos)
    # em 31/12 o último período ainda não fechou; em 01/01 o ano velho está completo
    assert periodos(D(2026, 12, 31), 2026) == todos[:-1]
    assert periodos(D(2027, 1, 1), 2026) == todos
    assert periodos(D(2027, 1, 15), 2026) == todos
    # nenhum período de 2027 antes de o primeiro fechar
    assert periodos(D(2027, 1, 15), 2027) == []
    assert _anos(familia.dataset_id, D(2027, 1, 15)) == list(
        range(familia.ano_inicio or 0, 2027)
    )
    # com o ano velho completo, o ano novo entra período a período
    assert periodos(D(2027, 12, 31), 2027) == todos[:-1]
    assert periodos(D(2028, 1, 15), 2027) == todos
    assert periodos(D(2028, 1, 15), 2028) == []


def test_primeiro_periodo_de_2027_entra_depois_de_fechado() -> None:
    def periodos(grupo: str, hoje: dt.date) -> list[int]:
        return [
            e["periodo"] for e in list_datasets(grupo, hoje=hoje) if e["year"] == 2027
        ]

    # bimestre: fecha em fevereiro; quadrimestre: fecha em abril
    assert periodos("rreo", D(2027, 2, 28)) == []
    assert periodos("rreo", D(2027, 3, 1)) == [1]
    assert periodos("rgf", D(2027, 4, 30)) == []
    assert periodos("rgf", D(2027, 5, 1)) == [1]


def test_periodo_novo_usa_o_padrao_de_id_e_slug() -> None:
    por_id = {e["id"]: e for e in list_datasets("rreo", hoje=D(2027, 3, 1))}
    nova = [e for e in por_id.values() if e["year"] == 2027]
    assert len(nova) == 1
    assert nova[0]["pending_publication"] is True
    assert nova[0]["slug"].startswith("bim1-")
    assert nova[0]["id"] == f"rreo_2027_{nova[0]['slug']}"


# -- período do ano velho que a fonte ainda não publicou -------------------------------


def _entrada(grupo: str, hoje: dt.date, ano: int, periodo: int | None = None) -> dict:
    return next(
        e
        for e in list_datasets(grupo, hoje=hoje)
        if e["year"] == ano and e.get("periodo") == periodo
    )


@pytest.mark.parametrize(
    ("grupo", "periodo", "hoje", "pendente"),
    [
        # 6º bimestre de 2026: prazo legal 30/01/2027, mais 30 dias de folga
        ("rreo", 6, D(2027, 1, 1), True),
        ("rreo", 6, D(2027, 1, 15), True),
        ("rreo", 6, D(2027, 3, 1), True),
        ("rreo", 6, D(2027, 3, 2), False),
        # 3º quadrimestre de 2026: mesmo prazo
        ("rgf", 3, D(2027, 1, 1), True),
        ("rgf", 3, D(2027, 3, 2), False),
        # os períodos que já venciam antes da virada não voltam a ser pendentes
        ("rreo", 5, D(2027, 1, 1), False),
        ("rgf", 2, D(2027, 1, 1), False),
    ],
)
def test_periodo_do_ano_velho_e_pendente_ate_o_prazo_mais_a_folga(
    grupo: str, periodo: int, hoje: dt.date, pendente: bool
) -> None:
    entrada = _entrada(grupo, hoje, 2026, periodo)
    assert entrada.get("pending_publication", False) is pendente


@pytest.mark.parametrize(
    ("hoje", "pendente"),
    [
        (D(2027, 1, 1), True),
        (D(2027, 4, 30), True),  # prazo legal da DCA de 2026
        (D(2027, 5, 30), True),
        (D(2027, 5, 31), False),
    ],
)
def test_dca_do_ano_velho_e_pendente_ate_o_prazo_mais_a_folga(
    hoje: dt.date, pendente: bool
) -> None:
    assert _entrada("dca", hoje, 2026).get("pending_publication", False) is pendente
    # o exercício de dois anos atrás já está fechado
    assert "pending_publication" not in _entrada("dca", hoje, 2025)


def test_virada_de_2027_para_2028_repete_o_mesmo_padrao() -> None:
    assert _entrada("rreo", D(2028, 1, 15), 2027, 6)["pending_publication"] is True
    assert _entrada("rgf", D(2028, 1, 15), 2027, 3)["pending_publication"] is True
    assert _entrada("dca", D(2028, 1, 15), 2027)["pending_publication"] is True
    assert "pending_publication" not in _entrada("dca", D(2028, 1, 15), 2026)


def test_extrato_do_ano_velho_nao_fica_pendente() -> None:
    # a fonte sempre tem entregas de um exercício que já terminou
    entrada = _entrada("extrato-entregas", D(2027, 1, 15), 2026)
    assert "pending_publication" not in entrada


# -- o relógio do catálogo e o do sync são o mesmo (UTC) ------------------------------


def test_catalogo_e_sync_usam_o_mesmo_dia_entre_21h_e_24h_de_31_de_dezembro(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """22h de 31/12 em Brasília já é 01/01 em UTC: o ``sync`` conta 2027, e o catálogo
    sem ``hoje=`` também tem de listar 2027 (antes usava a data local, 2026)."""
    import types

    from siconfi_fetcher import catalog, constants
    from siconfi_fetcher.plugin import fetcher

    class _Data(dt.date):
        @classmethod
        def today(cls) -> _Data:
            return cls(2026, 12, 31)  # data local, UTC-3

    class _Instante(dt.datetime):
        @classmethod
        def now(cls, tz: dt.tzinfo | None = None) -> _Instante:
            if tz is None:
                return cls(2026, 12, 31, 22, 0)
            return cls(2027, 1, 1, 1, 0, tzinfo=dt.UTC)

    relogio = types.SimpleNamespace(
        date=_Data, datetime=_Instante, UTC=dt.UTC, timedelta=dt.timedelta
    )
    monkeypatch.setattr(catalog, "dt", relogio)
    monkeypatch.setattr(constants, "dt", relogio)
    monkeypatch.setattr(
        fetcher, "agora", lambda: dt.datetime(2027, 1, 1, 1, 0, tzinfo=dt.UTC)
    )

    assert fetcher.hoje() == D(2027, 1, 1)
    assert constants.ano_corrente() == 2027
    anos = {e["year"] for e in catalog.list_datasets("dca")}
    assert max(anos) == fetcher.hoje().year == 2027
