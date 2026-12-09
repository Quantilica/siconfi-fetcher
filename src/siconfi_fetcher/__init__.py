"""Coletor e conversor Lake Hive dos dados do SICONFI (entes, extrato de entregas, DCA, RREO, RGF e MSC)."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("siconfi-fetcher")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = ["__version__"]
