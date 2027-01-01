"""API obsoleta: avisa quando usada, não quando importada."""

from __future__ import annotations

import gzip
import subprocess
import sys
import warnings

from siconfi_fetcher.bruto import comprimir


def _avisa_aqui(nome, uso):
    with warnings.catch_warnings(record=True) as avisos:
        warnings.simplefilter("always")
        resultado = uso()
    (aviso,) = [a for a in avisos if a.category is DeprecationWarning]
    assert nome in str(aviso.message)
    assert "MAJOR" in str(aviso.message)
    # stacklevel certo: o aviso aponta para quem usou o nome.
    assert aviso.filename == __file__
    return resultado


def test_comprimir_avisa():
    dados = _avisa_aqui("comprimir", lambda: comprimir(b"x\n"))
    assert gzip.decompress(dados) == b"x\n"


def test_importar_nao_avisa():
    codigo = "import siconfi_fetcher, siconfi_fetcher.bruto"
    subprocess.run(
        [sys.executable, "-W", "error::DeprecationWarning", "-c", codigo], check=True
    )
