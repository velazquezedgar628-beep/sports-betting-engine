"""Contratos canónicos para integrar datos de distintos proveedores."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Protocol


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def normalize_label(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", normalized.casefold()).strip()


def canonical_event_key(
    sport_key: str, event_date: str, participant_a: str, participant_b: str
) -> str:
    """Identity hint shared across feeds; ambiguous matches remain reviewable."""
    date_part = str(event_date or "unknown")[:10]
    sport_family = normalize_label(sport_key).split(" ")[0].split("_")[0]
    identity = "|".join(
        (sport_family, date_part,
         normalize_label(participant_a), normalize_label(participant_b))
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]


@dataclass(frozen=True)
class SourceRecord:
    source: str
    kind: str
    external_id: str
    observed_at: str
    sport_key: str | None
    competition: str | None
    event_key: str | None
    payload: dict[str, Any]

    def validate(self) -> None:
        if not self.source.strip() or not self.kind.strip() or not self.external_id.strip():
            raise ValueError("Cada registro requiere fuente, tipo e identificador externo.")
        datetime.fromisoformat(self.observed_at.replace("Z", "+00:00"))
        if not isinstance(self.payload, dict):
            raise ValueError("El payload canónico debe ser un objeto JSON.")

    def json_payload(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class DataSource(Protocol):
    name: str

    def fetch(self, **options: Any) -> Iterable[SourceRecord]: ...
