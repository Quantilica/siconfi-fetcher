"""Gravação do bruto: JSONL determinístico, uma versão nova só se o dado mudou.

O bruto é o que a API devolveu, linha a linha, sem tirar nem renomear campo. As
linhas saem ordenadas pelo próprio texto e o ``gzip`` não leva data, então o mesmo
conjunto de linhas dá sempre os mesmos bytes.

Como a API não manda ``ETag`` nem ``Last-Modified``, o carimbo ``@AAAAMMDD`` é o dia
da coleta e a decisão de guardar vem do conteúdo: o hash das linhas (sem a
compressão) é comparado com o da versão vigente. Igual: a cópia nova não é gravada
e o manifesto da vigente anota a reverificação em ``metadata["verificado_em"]``.
Diferente: a versão nova fica ao lado da anterior (nada se apaga).
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import warnings
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

from quantilica.core.dates import isoformat_utc
from quantilica.core.lake import file_key
from quantilica.core.manifests import (
    DownloadManifest,
    SourceMetadata,
    read_manifest_sidecar,
    write_manifest_sidecar,
)

__all__ = [
    "NORMALIZER",
    "Gravacao",
    "conferido_sem_linhas",
    "gravar_versao",
    "ler_linhas",
    "registrar_sem_linhas",
    "limpar_sem_linhas",
    "serializar",
    "ultima_versao",
    "verificado_em",
]

NORMALIZER = "siconfi-linhas-v1"
"""Gravado em ``DownloadManifest.normalizer`` junto do ``content_sha256``."""

_CARIMBO = re.compile(r"@(\d{8})(?:T(\d{6}))?")

Status = Literal["created", "updated", "unchanged"]


def texto_da_linha(row: Mapping[str, Any] | str) -> str:
    """A linha em JSON compacto (UTF-8); o texto já serializado passa como está."""
    if isinstance(row, str):
        return row
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def serializar(rows: Iterable[Mapping[str, Any] | str]) -> bytes:
    """As linhas em JSONL, ordenadas pelo texto da linha (UTF-8, sem espaços extras)."""
    textos = sorted(texto_da_linha(r) for r in rows)
    return ("\n".join(textos) + "\n").encode("utf-8") if textos else b""


def comprimir(conteudo: bytes) -> bytes:
    """``gzip`` sem data nem nome de arquivo (mesmos bytes para o mesmo conteúdo).

    .. deprecated::
        Sai na próxima versão MAJOR. Use ``gzip.GzipFile(fileobj=..., mode="wb",
        mtime=0, compresslevel=6)``, que dá os mesmos bytes.
    """
    warnings.warn(
        "comprimir está obsoleto e sai na próxima versão MAJOR; use "
        "gzip.GzipFile(mode='wb', mtime=0, compresslevel=6), que dá os mesmos bytes",
        DeprecationWarning,
        stacklevel=2,
    )
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=6) as gz:
        gz.write(conteudo)
    return buffer.getvalue()


BLOCO = 20_000
"""Linhas por bloco ao gravar: o arquivo não passa inteiro pela memória."""


def _gravar_comprimido(tmp: Path, textos: Sequence[str]) -> str:
    """Grava ``textos`` (já ordenados) em ``tmp`` e devolve o sha256 do conteúdo.

    Mesmos bytes de ``comprimir(serializar(...))``, sem montar o texto inteiro.
    """
    digest = hashlib.sha256()
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "wb") as fh:
        with gzip.GzipFile(
            filename="", fileobj=fh, mode="wb", mtime=0, compresslevel=6
        ) as gz:
            for i in range(0, len(textos), BLOCO):
                bloco = ("\n".join(textos[i : i + BLOCO]) + "\n").encode("utf-8")
                gz.write(bloco)
                digest.update(bloco)
        fh.flush()
        os.fsync(fh.fileno())
    return digest.hexdigest()


def ler_linhas(path: Path) -> list[dict[str, Any]]:
    """As linhas de um bruto (``.jsonl`` ou ``.jsonl.gz``)."""
    aberto = gzip.open if path.name.endswith(".gz") else open
    with aberto(path, "rt", encoding="utf-8") as fh:
        return [json.loads(linha) for linha in fh if linha.strip()]


def _carimbo(path: Path) -> str:
    achado = _CARIMBO.search(path.name)
    return f"{achado[1]}{achado[2] or '000000'}" if achado else ""


def ultima_versao(diretorio: Path, nome: str) -> Path | None:
    """A versão mais recente do arquivo lógico de ``nome`` em ``diretorio``."""
    if not diretorio.is_dir():
        return None
    chave = file_key(nome)
    candidatos = [
        p
        for p in diretorio.iterdir()
        if p.is_file()
        and not p.name.endswith((".manifest.json", ".tmp"))
        and not p.name.startswith(".")
        and file_key(p.name) == chave
    ]
    return max(candidatos, key=_carimbo, default=None)


def verificado_em(manifest: DownloadManifest) -> dt.datetime | None:
    """Quando o conteúdo do arquivo foi conferido pela última vez com a fonte."""
    datas: list[dt.datetime] = []
    for texto in (manifest.fetched_at, manifest.metadata.get("verificado_em")):
        if not texto:
            continue
        try:
            data = dt.datetime.fromisoformat(str(texto))
        except ValueError:
            continue
        datas.append(data if data.tzinfo else data.replace(tzinfo=dt.UTC))
    return max(datas, default=None)


def _estado_sem_linhas(diretorio: Path, nome: str) -> Path:
    """Arquivo de estado da conferência sem linhas (oculto, ao lado do bruto)."""
    return diretorio / f".{file_key(nome)}.sem-linhas.json"


def registrar_sem_linhas(diretorio: Path, nome: str, agora: dt.datetime) -> Path:
    """Anota que a fonte foi consultada e ainda não devolveu linhas para ``nome``.

    Não é dado: é um arquivo pequeno e oculto (o conversor do lake e a busca da
    última versão o ignoram), que só guarda o instante da conferência para a janela
    de frescor valer também quando a entrada ainda não foi publicada.
    """
    destino = _estado_sem_linhas(diretorio, nome)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        tmp.write_text(
            json.dumps({"verificado_em": isoformat_utc(agora)}) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)
    return destino


def conferido_sem_linhas(diretorio: Path, nome: str) -> dt.datetime | None:
    """O instante da última conferência sem linhas de ``nome`` (ou ``None``)."""
    try:
        texto = json.loads(_estado_sem_linhas(diretorio, nome).read_text("utf-8"))
        data = dt.datetime.fromisoformat(str(texto["verificado_em"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return data if data.tzinfo else data.replace(tzinfo=dt.UTC)


def limpar_sem_linhas(diretorio: Path, nome: str) -> None:
    """Remove a anotação de conferência sem linhas (a fonte passou a ter dado)."""
    _estado_sem_linhas(diretorio, nome).unlink(missing_ok=True)


@dataclass(frozen=True)
class Gravacao:
    """O que :func:`gravar_versao` fez."""

    status: Status
    path: Path
    linhas: int
    content_sha256: str


def _hash_do_arquivo(path: Path) -> str:
    aberto = gzip.open if path.name.endswith(".gz") else open
    h = hashlib.sha256()
    with aberto(path, "rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def gravar_versao(
    destino: Path,
    rows: Iterable[Mapping[str, Any] | str],
    *,
    dataset_id: str,
    url: str,
    source_id: str,
    producer: str,
    metadata: Mapping[str, Any] | None = None,
    agora: dt.datetime | None = None,
) -> Gravacao:
    """Grava ``rows`` em ``destino`` (``nome@AAAAMMDD.jsonl.gz``) se o dado mudou.

    ``destino`` já leva o carimbo do dia. Com versão anterior de mesmo conteúdo, nada
    é gravado: o manifesto da anterior ganha ``verificado_em`` e ela é devolvida.
    Com conteúdo diferente e o mesmo nome (segunda coleta do dia), o carimbo ganha a
    hora (``@AAAAMMDDTHHMMSS``). ``rows`` pode trazer linhas já em texto JSON.
    """
    agora = agora or dt.datetime.now(dt.UTC)
    textos = sorted(texto_da_linha(r) for r in rows)
    quantas = len(textos)
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        digest = _gravar_comprimido(tmp, textos)
        textos.clear()

        anterior = ultima_versao(destino.parent, destino.name)
        if anterior is not None:
            manifest = read_manifest_sidecar(anterior)
            anterior_digest = manifest.content_sha256 if manifest else None
            if anterior_digest is None:
                anterior_digest = _hash_do_arquivo(anterior)
            if anterior_digest == digest:
                if manifest is not None:
                    write_manifest_sidecar(
                        anterior,
                        replace(
                            manifest,
                            content_sha256=digest,
                            normalizer=manifest.normalizer or NORMALIZER,
                            metadata={
                                **manifest.metadata,
                                "verificado_em": isoformat_utc(agora),
                            },
                        ),
                    )
                return Gravacao("unchanged", anterior, quantas, digest)

        alvo = destino
        if alvo.exists():
            stem, _, resto = alvo.name.partition("@")
            ext = resto.partition(".")[2]
            alvo = alvo.with_name(f"{stem}@{agora:%Y%m%dT%H%M%S}.{ext}")
        os.replace(tmp, alvo)
    finally:
        tmp.unlink(missing_ok=True)
    manifest = DownloadManifest.from_file(
        source_id=source_id,
        dataset_id=dataset_id,
        url=url,
        file_path=alvo,
        path=alvo.name,
        producer=producer,
        metadata={
            **(metadata or {}),
            "linhas": quantas,
            "verificado_em": isoformat_utc(agora),
        },
    )
    manifest = replace(
        manifest,
        fetched_at=isoformat_utc(agora),
        source_meta=SourceMetadata(
            content_type="application/x-ndjson",
            content_length=manifest.size_bytes,
            requested_url=url,
            modified_source="coleta",
        ),
        content_sha256=digest,
        normalizer=NORMALIZER,
    )
    write_manifest_sidecar(alvo, manifest)
    return Gravacao("created" if anterior is None else "updated", alvo, quantas, digest)
