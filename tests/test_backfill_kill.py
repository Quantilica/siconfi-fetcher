"""PORTÃO DA MSC nº 1: o processo morto no meio retoma sem duplicar linha.

Roda o ``backfill --msc`` de verdade (outro processo) contra o servidor falso, mata
o processo no meio com ``SIGKILL`` (morte sem aviso, como falta de energia ou o
OOM-killer) e com ``SIGTERM`` (a parada do serviço), roda de novo e confere que o
bruto final tem cada linha da fonte exatamente uma vez.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

import pytest

from .conftest import Api, mscs_esperadas, registrar_msc
from .helpers import canonico, linhas_do_bruto

DATASETS = ("msc-movimento", "msc-saldo-inicial")
ENTE = 11
ANOS = (2024, 2025)
UNIDADES = 2 * (96 + 8)
POR_GRUPO = UNIDADES // len(ANOS)
WORKERS = 3
"""Consultas em voo do ``backfill --msc`` nestes testes (``--workers``)."""


def _esperado() -> Counter[str]:
    return Counter(canonico(r) for r in mscs_esperadas([ENTE], list(ANOS), 2026, 12))


def _comando(saida: Path) -> list[str]:
    return [
        sys.executable,
        "-m",
        "siconfi_fetcher.cli",
        "backfill",
        "--msc",
        "-o",
        str(saida),
        "--ente",
        str(ENTE),
        "--ano-inicio",
        str(ANOS[0]),
        "--ano-fim",
        str(ANOS[-1]),
    ]


def _msc(api: Api) -> int:
    return sum(
        api.contar(e) for e in ("msc_patrimonial", "msc_orcamentaria", "msc_controle")
    )


def _iniciar(api: Api, saida: Path) -> subprocess.Popen[str]:
    env = {**os.environ, "SICONFI_API_URL": api.url, "PYTHONUNBUFFERED": "1"}
    return subprocess.Popen(
        [*_comando(saida), "--workers", str(WORKERS)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _devagar(api: Api) -> None:
    """Atrasa cada consulta da MSC em 20 ms (o ritmo da fatia do ``--max-minutos``)."""

    def hook(endpoint: str, _params: dict[str, str]) -> None:
        if endpoint.startswith("msc_"):
            time.sleep(0.02)

    api.ao_receber = hook


class _Congelador:
    """Servidor que, ao chegar na ``depois_de``-ésima consulta, congela todas as
    seguintes até ``liberar()``: quando o kill chega, só há em voo as ``WORKERS``
    consultas presas, nenhuma velocidade de runner muda isso."""

    def __init__(self, api: Api, depois_de: int) -> None:
        self.api = api
        self.depois_de = depois_de
        self.chegou = threading.Event()
        self._solta = threading.Event()
        self._lock = threading.Lock()
        self._presas = 0
        api.ao_receber = self._hook

    def _hook(self, endpoint: str, _params: dict[str, str]) -> None:
        if not endpoint.startswith("msc_"):
            return
        if self.chegou.is_set():
            with self._lock:
                self._presas += 1
            self._solta.wait(timeout=60)
            return
        time.sleep(0.02)
        if _msc(self.api) >= self.depois_de:
            self.chegou.set()

    def liberar(self) -> None:
        self._solta.set()

    def esperar_quietude(self, saida: Path) -> None:
        """Espera as ``WORKERS`` consultas presas e o jornal em dia com o que o
        servidor já respondeu: a partir daí o progresso é zero até o kill."""
        fim = time.monotonic() + 60
        estavel = 0
        while time.monotonic() < fim:
            with self._lock:
                presas = self._presas
            respondidas = _msc(self.api) - presas
            if presas == WORKERS and _no_jornal(saida) == respondidas:
                estavel += 1
                if estavel >= 3:
                    return
            else:
                estavel = 0
            time.sleep(0.05)
        raise AssertionError("o backfill não chegou à quietude antes do kill")


def _no_jornal(saida: Path) -> int:
    """Unidades já gravadas: as dos grupos fechados e as linhas do jornal aberto."""
    base = saida / ".backfill"
    fechados = 0
    checkpoint = base / "msc.json"
    if checkpoint.is_file():
        try:
            fechados = len(json.loads(checkpoint.read_text())["completed"])
        except (ValueError, KeyError):
            return -1
    abertas = 0
    for jornal in (base / "msc").glob("*.jsonl"):
        abertas += sum(1 for linha in jornal.read_bytes().split(b"\n") if linha)
    return fechados * POR_GRUPO + abertas


def _terminar(api: Api, saida: Path) -> subprocess.CompletedProcess[str]:
    api.ao_receber = None
    env = {**os.environ, "SICONFI_API_URL": api.url}
    return subprocess.run(
        _comando(saida), env=env, capture_output=True, text=True, timeout=120
    )


def _unidades_pedidas(api: Api) -> list[tuple[str, ...]]:
    return [tuple(sorted(p.items())) for e, p in api.pedidos if e.startswith("msc_")]


def _confere(api: Api, saida: Path, max_repetidas: int = WORKERS) -> None:
    """Confere o bruto e a retomada: cada unidade existe e o que foi pedido duas
    vezes é, no máximo, o que estava em voo quando o processo parou."""
    assert linhas_do_bruto(saida, DATASETS) == _esperado()
    assert list((saida / ".backfill" / "msc").glob("*.jsonl")) == []
    checkpoint = json.loads((saida / ".backfill" / "msc.json").read_text())
    assert sorted(checkpoint["completed"]) == [f"{ENTE}:{a}" for a in ANOS]
    assert checkpoint["failed"] == {}
    pedidas = _unidades_pedidas(api)
    repetidas = len(pedidas) - len(set(pedidas))
    assert repetidas <= max_repetidas, repetidas
    assert len(set(pedidas)) == UNIDADES


@pytest.fixture
def servidor(api: Api) -> Api:
    registrar_msc(api)
    return api


def test_kill_9_no_meio_e_retomada_sem_duplicar(servidor: Api, tmp_path: Path) -> None:
    saida = tmp_path / "bruto"
    congelador = _Congelador(servidor, depois_de=130)  # no meio do 2º grupo
    proc = _iniciar(servidor, saida)
    try:
        assert congelador.chegou.wait(timeout=90), "não chegou ao meio da carga"
        congelador.esperar_quietude(saida)
        proc.kill()  # SIGKILL: sem tratador, sem aviso
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
        congelador.liberar()
    assert proc.returncode == -signal.SIGKILL
    # parou no meio: um grupo fechado, o outro com jornal e sem bruto
    assert (saida / ".backfill" / "msc" / f"{ENTE}_{ANOS[1]}.jsonl").is_file()
    assert len(list((saida / "msc-movimento").glob("*.jsonl.gz"))) == 1

    fim = _terminar(servidor, saida)
    assert fim.returncode == 0, fim.stdout + fim.stderr
    # parado em quietude: só se repetem as consultas que estavam em voo
    _confere(servidor, saida)


def test_kill_9_com_linha_do_jornal_pela_metade(servidor: Api, tmp_path: Path) -> None:
    """A morte no meio da gravação deixa uma linha incompleta, que a retomada corta."""
    saida = tmp_path / "bruto"
    congelador = _Congelador(servidor, depois_de=60)
    proc = _iniciar(servidor, saida)
    try:
        assert congelador.chegou.wait(timeout=90)
        congelador.esperar_quietude(saida)
        proc.kill()
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
        congelador.liberar()
    jornal = saida / ".backfill" / "msc" / f"{ENTE}_{ANOS[0]}.jsonl"
    jornal.write_bytes(
        jornal.read_bytes() + b'{"u":"11:2024:11:3:period_change","rows":[{"va'
    )

    fim = _terminar(servidor, saida)
    assert fim.returncode == 0, fim.stdout + fim.stderr
    # as consultas em voo, mais a unidade da linha cortada
    _confere(servidor, saida, max_repetidas=WORKERS + 1)


def test_sigterm_para_limpo_e_retoma(servidor: Api, tmp_path: Path) -> None:
    saida = tmp_path / "bruto"
    congelador = _Congelador(servidor, depois_de=130)
    proc = _iniciar(servidor, saida)
    try:
        assert congelador.chegou.wait(timeout=90)
        congelador.esperar_quietude(saida)
        proc.send_signal(signal.SIGTERM)
        saida_texto, _ = proc.communicate(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
        congelador.liberar()
    assert proc.returncode == 0, saida_texto
    resumo, _ = json.JSONDecoder().raw_decode(saida_texto[saida_texto.index("{") :])
    assert resumo["motivo_da_parada"] == "sinal"
    assert (saida / ".backfill" / "msc.json").is_file()  # checkpoint gravado

    fim = _terminar(servidor, saida)
    assert fim.returncode == 0, fim.stdout + fim.stderr
    _confere(servidor, saida)


def test_max_minutos_limita_a_fatia_e_a_proxima_continua(
    servidor: Api, tmp_path: Path
) -> None:
    saida = tmp_path / "bruto"
    _devagar(servidor)
    env = {**os.environ, "SICONFI_API_URL": servidor.url}
    # 0,02 min = 1,2 s de fatia: o servidor falso leva 20 ms por consulta
    fatia = subprocess.run(
        [*_comando(saida), "--max-minutos", "0.02", "--workers", "1"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert fatia.returncode == 0, fatia.stdout + fatia.stderr
    resumo = json.loads(fatia.stdout[fatia.stdout.index("{") :])
    assert resumo["motivo_da_parada"] == "prazo"
    assert 0 < resumo["unidades_consultadas"] < UNIDADES

    fim = _terminar(servidor, saida)
    assert fim.returncode == 0, fim.stdout + fim.stderr
    _confere(servidor, saida)
