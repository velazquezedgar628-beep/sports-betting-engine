"""Registro explícito de conectores para evitar dependencias entre fuentes."""
from __future__ import annotations

from typing import Any

from src.intelligence.contracts import DataSource


class SourceRegistry:
    def __init__(self) -> None:
        self._sources: dict[str, DataSource] = {}

    def register(self, source: DataSource) -> None:
        key = source.name.strip().casefold()
        if not key:
            raise ValueError("El conector necesita un nombre.")
        if key in self._sources:
            raise ValueError(f"Ya existe un conector llamado {source.name}.")
        self._sources[key] = source

    def get(self, name: str) -> DataSource:
        try:
            return self._sources[name.strip().casefold()]
        except KeyError as exc:
            choices = ", ".join(sorted(self._sources)) or "ninguno"
            raise KeyError(f"Fuente desconocida: {name}. Disponibles: {choices}.") from exc

    def names(self) -> list[str]:
        return sorted(self._sources)
