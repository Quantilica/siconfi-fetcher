"""Parada por sinal: dois ou mais sinais seguidos são uma só parada limpa."""

from __future__ import annotations

import os
import signal
import threading
import time
import types
from collections.abc import Callable
from pathlib import Path

import pytest
from quantilica.core.http import HttpClient

from siconfi_fetcher import backfill
from siconfi_fetcher.backfill import Interrompido, Jornal, Parada, executar_msc
from siconfi_fetcher.client import SiconfiApi

from .conftest import Api, registrar_msc
from .helpers import linhas_do_bruto
from .test_backfill import DATASETS, ENTE_A, HOJE, _entes, _esperado

LIMITE = 10.0


def _sem_travar(fn: Callable[[], None]) -> None:
    """Roda ``fn`` num thread: se travar num lock, o teste falha em vez de pendurar."""
    erros: list[BaseException] = []

    def alvo() -> None:
        try:
            fn()
        except BaseException as exc:
            erros.append(exc)

    t = threading.Thread(target=alvo, daemon=True)
    t.start()
    t.join(LIMITE)
    assert not t.is_alive(), "o tratador travou"
    if erros:
        raise erros[0]


def test_so_o_primeiro_sinal_levanta_e_o_segundo_nao_bloqueia() -> None:
    parada = Parada()

    def cenario() -> None:
        with pytest.raises(Interrompido, match="SIGTERM"):
            parada._tratar(signal.SIGTERM, None)
        parada._tratar(signal.SIGTERM, None)  # não levanta
        parada._tratar(signal.SIGINT, None)  # nem outro sinal

    _sem_travar(cenario)
    assert parada.motivo == "sinal"
    assert parada.sinal == signal.SIGTERM  # o primeiro é o que vale


def test_sinais_dentro_de_protegido_so_marcam_e_nenhum_levanta_depois() -> None:
    parada = Parada()

    def cenario() -> None:
        with parada.protegido():
            parada._tratar(signal.SIGTERM, None)
            parada._tratar(signal.SIGTERM, None)
            assert parada.motivo == "sinal"
        # o primeiro sinal foi o da região protegida: a parada vale na unidade seguinte
        parada._tratar(signal.SIGTERM, None)

    _sem_travar(cenario)
    assert parada.sinal == signal.SIGTERM


def test_segundo_sinal_fora_de_protegido_depois_de_um_dentro_nao_levanta() -> None:
    parada = Parada()
    with parada.protegido():
        parada._tratar(signal.SIGINT, None)
    parada._tratar(signal.SIGTERM, None)
    assert parada.sinal == signal.SIGINT


def test_tratador_reentrante_durante_a_marcacao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Um sinal que chega no meio da marcação do primeiro não levanta nem trava."""
    parada = Parada()
    original = Parada.pedir
    aninhados: list[BaseException | None] = []

    def pedir(self: Parada, sinal: int | None = None) -> None:
        if not aninhados:
            aninhados.append(None)
            try:
                self._tratar(signal.SIGINT, None)  # o 2º sinal, dentro do tratador
            except BaseException as exc:
                aninhados[0] = exc
        original(self, sinal)

    monkeypatch.setattr(Parada, "pedir", pedir)

    def cenario() -> None:
        with pytest.raises(Interrompido, match="SIGTERM"):
            parada._tratar(signal.SIGTERM, None)

    _sem_travar(cenario)
    assert aninhados, "a marcação não foi exercitada"
    assert aninhados[0] is None, f"o sinal reentrante levantou {aninhados[0]!r}"
    assert parada.sinal in (signal.SIGTERM, signal.SIGINT)
    assert parada.motivo == "sinal"


def test_sinais_reais_seguidos_no_processo() -> None:
    parada = Parada()
    with parada.instalar():
        with pytest.raises(Interrompido):
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(LIMITE)
        os.kill(os.getpid(), signal.SIGTERM)  # o segundo só marca
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.05)  # o tratador roda no thread principal, entre instruções
    assert parada.motivo == "sinal"
    assert parada.sinal == signal.SIGTERM


def test_silenciar_nenhum_sinal_levanta() -> None:
    parada = Parada()
    parada.silenciar()
    parada._tratar(signal.SIGTERM, None)
    assert parada.sinal == signal.SIGTERM


def test_dois_sigterm_no_meio_da_carga_param_limpo_e_retomam(
    api: Api, tmp_path: Path
) -> None:
    """Dois sinais reais durante uma consulta: uma parada só e retomada sem sobra."""
    registrar_msc(api)
    vistos: list[int] = []

    def sinais(endpoint: str, _params: dict[str, str]) -> None:
        if endpoint.startswith("msc_"):
            vistos.append(1)
            if len(vistos) == 30:
                os.kill(os.getpid(), signal.SIGTERM)
                os.kill(os.getpid(), signal.SIGTERM)

    api.ao_receber = sinais
    parada = Parada()
    with (
        HttpClient(timeout=10, attempts=3, retry_base_delay=0.01) as cliente,
        parada.instalar(),
    ):
        primeira = executar_msc(
            SiconfiApi(cliente, api.url),
            tmp_path,
            _entes(ENTE_A),
            parada=parada,
            hoje=HOJE,
            ano_inicio=2024,
            ano_fim=2025,
        )
    assert primeira.motivo_da_parada == "sinal"
    assert parada.sinal == signal.SIGTERM
    for jornal in (tmp_path / ".backfill" / "msc").glob("*.jsonl"):
        assert Jornal(jornal).reparar() == 0

    api.ao_receber = None
    with HttpClient(timeout=10, attempts=3, retry_base_delay=0.01) as cliente:
        segunda = executar_msc(
            SiconfiApi(cliente, api.url),
            tmp_path,
            _entes(ENTE_A),
            parada=Parada(),
            hoje=HOJE,
            ano_inicio=2024,
            ano_fim=2025,
        )
    assert segunda.motivo_da_parada == "concluido"
    assert linhas_do_bruto(tmp_path, DATASETS) == _esperado([ENTE_A], [2024, 2025])


def test_segundo_sinal_no_encerramento_nao_vaza_interrompido(
    api: Api, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O 2º sinal cai no ``finally`` da execução, fora do ``except Interrompido``."""
    registrar_msc(api)
    vistos: list[int] = []

    def primeiro(endpoint: str, _params: dict[str, str]) -> None:
        if endpoint.startswith("msc_"):
            vistos.append(1)
            if len(vistos) == 20:
                os.kill(os.getpid(), signal.SIGTERM)

    api.ao_receber = primeiro

    def monotonic_com_sinal() -> float:
        if vistos:  # a segunda chamada é a do finally, com a parada já em curso
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(0.05)
        return time.monotonic()

    monkeypatch.setattr(
        backfill, "time", types.SimpleNamespace(monotonic=monotonic_com_sinal)
    )
    parada = Parada()
    with (
        HttpClient(timeout=10, attempts=3, retry_base_delay=0.01) as cliente,
        parada.instalar(),
    ):
        resultado = executar_msc(
            SiconfiApi(cliente, api.url),
            tmp_path,
            _entes(ENTE_A),
            parada=parada,
            hoje=HOJE,
            ano_inicio=2024,
            ano_fim=2025,
        )
    assert resultado.motivo_da_parada == "sinal"
