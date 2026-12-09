"""Layout do bruto do siconfi-fetcher.

``<saída>/<dataset_id>/<dataset_id>[_<ano>][_<slug>]@AAAAMMDD.jsonl.gz``:

* ``entes@20261209.jsonl.gz`` (retrato único);
* ``dca_2024_estados-capitais@20261209.jsonl.gz`` (o ``slug`` é o recorte de entes);
* ``rreo_2024_bim6-estados-capitais@...`` e ``rgf_2024_quad3-estados-capitais@...``
  (o período entra no ``slug``);
* ``msc-movimento_2025_3550308@...`` (o ``slug`` é o código IBGE do ente).

O carimbo é a data da coleta: a API não manda ``Last-Modified``. Uma versão nova só
é gravada quando o conteúdo mudou (:mod:`siconfi_fetcher.bruto`).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from quantilica.core.storage import BaseDataRepository, build_stamped_filename

__all__ = ["EXT", "DataRepository"]

EXT = "jsonl.gz"


class DataRepository(BaseDataRepository):
    """Gerencia o armazenamento local dos brutos do SICONFI."""

    def __init__(self, root: Path | str) -> None:
        super().__init__(root)

    def path_for_entry(
        self,
        entry: dict[str, Any],
        *,
        last_modified: dt.date | None = None,
    ) -> Path:
        """Caminho local de uma entrada do catálogo."""
        group = entry.get("group", "default")
        ext = entry.get("ext", EXT)
        base_id = entry.get("base_id", entry.get("id", "dataset"))
        year = entry.get("year")
        filename = build_stamped_filename(
            base_id,
            None if year is None else int(year),
            entry.get("slug"),
            ext=ext,
            timestamp=last_modified,
        )
        return self.storage.path_for(f"{group}/{filename}")
