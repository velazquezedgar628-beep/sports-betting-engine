"""Ejecución trazable de conectores y persistencia idempotente."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.intelligence.registry import SourceRegistry
from src.intelligence.store import IntelligenceStore


class IngestionPipeline:
    def __init__(self, registry: SourceRegistry, store: IntelligenceStore) -> None:
        self.registry = registry
        self.store = store

    def ingest(self, source_name: str, **options: Any) -> dict[str, Any]:
        source = self.registry.get(source_name)
        started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        run_id = self.store.start_run(source.name, started_at)
        try:
            records = list(source.fetch(**options))
            result = self.store.ingest_batch(records)
            self.store.finish_run(run_id, "success", len(records), None)
            return {"run_id": run_id, "source": source.name, "status": "success", **result}
        except Exception as exc:
            self.store.finish_run(run_id, "error", 0, str(exc)[:1000])
            raise
