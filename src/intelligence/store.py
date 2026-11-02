"""Índice histórico local con procedencia, deduplicación y snapshots inmutables."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from src.intelligence.contracts import SourceRecord


class IntelligenceStore:
    def __init__(self, database_path: str | Path | None = None) -> None:
        configured = database_path or os.getenv(
            "INTELLIGENCE_DB_PATH", "data/intelligence/sports.sqlite3"
        )
        self.path = Path(configured)
        self._fts_available = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS source_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    records_seen INTEGER NOT NULL DEFAULT 0,
                    error TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_source_runs_source_started
                    ON source_runs(source, started_at DESC);
                CREATE TABLE IF NOT EXISTS source_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    event_key TEXT,
                    sport_key TEXT,
                    competition TEXT,
                    observed_at TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    UNIQUE(source, kind, external_id, content_hash)
                );
                CREATE INDEX IF NOT EXISTS idx_records_event
                    ON source_records(event_key, observed_at DESC);
                CREATE TABLE IF NOT EXISTS events (
                    event_key TEXT PRIMARY KEY,
                    sport_key TEXT NOT NULL,
                    competition TEXT,
                    scheduled_at TEXT,
                    participant_a TEXT,
                    participant_b TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_events_sport_schedule
                    ON events(sport_key, scheduled_at);
                CREATE TABLE IF NOT EXISTS quote_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_key TEXT NOT NULL,
                    sport_key TEXT NOT NULL,
                    source TEXT NOT NULL,
                    bookmaker_key TEXT NOT NULL,
                    market_key TEXT NOT NULL,
                    selection_key TEXT NOT NULL,
                    line REAL,
                    decimal_odds REAL NOT NULL,
                    captured_at TEXT NOT NULL,
                    source_record_id INTEGER NOT NULL REFERENCES source_records(id)
                );
                CREATE INDEX IF NOT EXISTS idx_quotes_event_time
                    ON quote_snapshots(event_key, market_key, selection_key, captured_at DESC);
                CREATE INDEX IF NOT EXISTS idx_quotes_sport_time
                    ON quote_snapshots(sport_key, captured_at DESC);
                CREATE TABLE IF NOT EXISTS final_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_key TEXT NOT NULL,
                    sport_key TEXT NOT NULL,
                    competition TEXT,
                    event_date TEXT NOT NULL,
                    participant_a TEXT NOT NULL,
                    participant_b TEXT NOT NULL,
                    score_a REAL,
                    score_b REAL,
                    outcome TEXT NOT NULL,
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    source_record_id INTEGER NOT NULL REFERENCES source_records(id),
                    UNIQUE(source, external_id)
                );
                CREATE INDEX IF NOT EXISTS idx_results_sport_date
                    ON final_results(sport_key, event_date DESC);
                CREATE TABLE IF NOT EXISTS entity_aliases (
                    source TEXT NOT NULL,
                    external_entity_id TEXT NOT NULL,
                    canonical_entity_id TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    country_code TEXT,
                    PRIMARY KEY(source, external_entity_id)
                );
                CREATE INDEX IF NOT EXISTS idx_alias_canonical
                    ON entity_aliases(canonical_entity_id);
                CREATE TABLE IF NOT EXISTS model_registry (
                    name TEXT NOT NULL,
                    version TEXT NOT NULL,
                    sport_key TEXT NOT NULL,
                    target TEXT NOT NULL,
                    trained_at TEXT NOT NULL,
                    data_through TEXT NOT NULL,
                    training_records INTEGER NOT NULL,
                    validation_brier REAL,
                    validation_log_loss REAL,
                    validation_method TEXT NOT NULL,
                    artifact_uri TEXT,
                    active INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(name,version,sport_key)
                );
                CREATE INDEX IF NOT EXISTS idx_models_active_sport
                    ON model_registry(sport_key,active);
                CREATE TABLE IF NOT EXISTS model_forecasts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_key TEXT NOT NULL,
                    sport_key TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    target TEXT NOT NULL,
                    issued_at TEXT NOT NULL,
                    probabilities_json TEXT NOT NULL,
                    UNIQUE(event_key,model_name,model_version,target,issued_at)
                );
                CREATE INDEX IF NOT EXISTS idx_forecasts_event
                    ON model_forecasts(event_key,issued_at DESC);
            """)
            try:
                db.execute(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS event_search USING fts5("
                    "event_key UNINDEXED, sport_key, competition, participant_a, participant_b, "
                    "tokenize='unicode61 remove_diacritics 2')"
                )
                self._fts_available = True
            except sqlite3.OperationalError:
                self._fts_available = False
            db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_quote_snapshot_dedup ON quote_snapshots("
                "event_key,source,bookmaker_key,market_key,selection_key,"
                "COALESCE(line,-999999),captured_at)"
            )

    def start_run(self, source: str, started_at: str) -> int:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO source_runs(source, started_at, status) VALUES (?, ?, 'running')",
                (source, started_at),
            )
            return int(cursor.lastrowid)

    def finish_run(self, run_id: int, status: str, records_seen: int, error: str | None) -> None:
        with self._connect() as db:
            db.execute(
                "UPDATE source_runs SET finished_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), "
                "status = ?, records_seen = ?, error = ? WHERE id = ?",
                (status, records_seen, error, run_id),
            )

    def ingest_batch(self, records: Iterable[SourceRecord]) -> dict[str, int]:
        counts = {"records_new": 0, "quote_snapshots": 0, "results_new": 0, "events_indexed": 0}
        with self._connect() as db:
            for record in records:
                record.validate()
                payload_json = json.dumps(record.payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                digest = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
                cursor = db.execute(
                    "INSERT OR IGNORE INTO source_records "
                    "(source,kind,external_id,event_key,sport_key,competition,observed_at,content_hash,payload_json) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (record.source, record.kind, record.external_id, record.event_key,
                     record.sport_key, record.competition, record.observed_at, digest, payload_json),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    counts["records_new"] += 1
                    record_row = db.execute(
                        "SELECT id FROM source_records WHERE source=? AND kind=? AND external_id=? AND content_hash=?",
                        (record.source, record.kind, record.external_id, digest),
                    ).fetchone()
                else:
                    record_row = db.execute(
                        "SELECT id FROM source_records WHERE source=? AND kind=? AND external_id=? AND content_hash=?",
                        (record.source, record.kind, record.external_id, digest),
                    ).fetchone()
                record_id = int(record_row["id"])

                if record.kind == "odds_event":
                    self._upsert_event(db, record)
                    counts["events_indexed"] += 1
                    counts["quote_snapshots"] += self._store_quotes(db, record, record_id)
                elif record.kind == "final_result":
                    self._upsert_event(db, record)
                    counts["events_indexed"] += 1
                    counts["results_new"] += self._store_result(db, record, record_id)
        return counts

    def _upsert_event(self, db: sqlite3.Connection, record: SourceRecord) -> None:
        if not record.event_key or not record.sport_key:
            return
        payload = record.payload
        db.execute(
            "INSERT INTO events(event_key,sport_key,competition,scheduled_at,participant_a,participant_b,updated_at) "
            "VALUES(?,?,?,?,?,?,?) ON CONFLICT(event_key) DO UPDATE SET "
            "competition=COALESCE(excluded.competition,events.competition), "
            "scheduled_at=COALESCE(excluded.scheduled_at,events.scheduled_at), "
            "participant_a=COALESCE(excluded.participant_a,events.participant_a), "
            "participant_b=COALESCE(excluded.participant_b,events.participant_b), updated_at=excluded.updated_at",
            (record.event_key, record.sport_key, record.competition,
             payload.get("inicio") or payload.get("event_date"),
             payload.get("local") or payload.get("participant_a"),
             payload.get("visitante") or payload.get("participant_b"), record.observed_at),
        )
        if self._fts_available:
            db.execute("DELETE FROM event_search WHERE event_key = ?", (record.event_key,))
            db.execute(
                "INSERT INTO event_search(event_key,sport_key,competition,participant_a,participant_b) "
                "VALUES(?,?,?,?,?)",
                (record.event_key, record.sport_key, record.competition or "",
                 payload.get("local") or payload.get("participant_a") or "",
                 payload.get("visitante") or payload.get("participant_b") or ""),
            )

    @staticmethod
    def _store_quotes(db: sqlite3.Connection, record: SourceRecord, record_id: int) -> int:
        if not record.event_key or not record.sport_key:
            return 0
        count = 0
        for market in record.payload.get("mercados", []):
            try:
                odds = float(market.get("cuota_ofrecida"))
                if odds <= 1:
                    continue
                line = market.get("linea")
                line = float(line) if line is not None else None
                selection = str(market.get("opcion_key") or market.get("opcion_nombre") or "")
                bookmaker = str(market.get("casa_key") or market.get("casa_apuestas") or "")
                market_key = str(market.get("tipo_mercado") or "")
                if not selection or not bookmaker or not market_key:
                    continue
                cursor = db.execute(
                    "INSERT OR IGNORE INTO quote_snapshots "
                    "(event_key,sport_key,source,bookmaker_key,market_key,selection_key,line,decimal_odds,captured_at,source_record_id) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (record.event_key, record.sport_key, record.source, bookmaker, market_key,
                     selection, line, odds, record.observed_at, record_id),
                )
                count += max(0, cursor.rowcount)
            except (TypeError, ValueError, OverflowError):
                continue
        return count

    @staticmethod
    def _store_result(db: sqlite3.Connection, record: SourceRecord, record_id: int) -> int:
        payload = record.payload
        required = ("event_date", "participant_a", "participant_b", "outcome")
        if not record.event_key or not record.sport_key or any(not payload.get(key) for key in required):
            return 0
        cursor = db.execute(
            "INSERT OR IGNORE INTO final_results "
            "(event_key,sport_key,competition,event_date,participant_a,participant_b,score_a,score_b,outcome,source,external_id,source_record_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (record.event_key, record.sport_key, record.competition, payload["event_date"],
             payload["participant_a"], payload["participant_b"], payload.get("score_a"),
             payload.get("score_b"), payload["outcome"], record.source, record.external_id, record_id),
        )
        return max(0, cursor.rowcount)

    def fetch_quotes(self, hours: int = 24, sport_key: str | None = None) -> list[dict[str, Any]]:
        where = "captured_at >= strftime('%Y-%m-%dT%H:%M:%SZ','now',?)"
        params: list[Any] = [f"-{hours} hours"]
        if sport_key:
            where += " AND sport_key = ?"
            params.append(sport_key)
        with self._connect() as db:
            rows = db.execute(
                "SELECT q.*,e.competition,e.scheduled_at,e.participant_a,e.participant_b "
                f"FROM quote_snapshots q LEFT JOIN events e USING(event_key) WHERE {where} "
                "ORDER BY captured_at ASC", params,
            ).fetchall()
        return [dict(row) for row in rows]

    def overview(self) -> dict[str, Any]:
        with self._connect() as db:
            counts = {
                "events": db.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                "quote_snapshots": db.execute("SELECT COUNT(*) FROM quote_snapshots").fetchone()[0],
                "historical_results": db.execute("SELECT COUNT(*) FROM final_results").fetchone()[0],
                "sources": db.execute("SELECT COUNT(DISTINCT source) FROM source_runs").fetchone()[0],
                "registered_models": db.execute("SELECT COUNT(*) FROM model_registry").fetchone()[0],
                "forecast_records": db.execute("SELECT COUNT(*) FROM model_forecasts").fetchone()[0],
            }
            by_sport = [dict(row) for row in db.execute(
                "SELECT sport_key, COUNT(DISTINCT event_key) AS events "
                "FROM (SELECT sport_key,event_key FROM events UNION ALL "
                "SELECT sport_key,event_key FROM final_results) GROUP BY sport_key ORDER BY events DESC"
            ).fetchall()]
            latest_runs = [dict(row) for row in db.execute(
                "SELECT source,started_at,finished_at,status,records_seen,error FROM source_runs "
                "ORDER BY started_at DESC LIMIT 10"
            ).fetchall()]
            models = [dict(row) for row in db.execute(
                "SELECT name,version,sport_key,target,trained_at,data_through,training_records,"
                "validation_brier,validation_log_loss,validation_method,active "
                "FROM model_registry ORDER BY active DESC,trained_at DESC LIMIT 20"
            ).fetchall()]
        return {**counts, "by_sport": by_sport, "latest_source_runs": latest_runs, "models": models}

    def save_model_card(self, card: Any, artifact_uri: str | None = None, active: bool = False) -> None:
        if card.training_records < 0:
            raise ValueError("training_records no puede ser negativo.")
        with self._connect() as db:
            if active:
                db.execute("UPDATE model_registry SET active=0 WHERE sport_key=? AND target=?",
                           (card.sport_key, card.target))
            db.execute(
                "INSERT INTO model_registry(name,version,sport_key,target,trained_at,data_through,"
                "training_records,validation_brier,validation_log_loss,validation_method,artifact_uri,active) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(name,version,sport_key) DO UPDATE SET "
                "target=excluded.target,trained_at=excluded.trained_at,data_through=excluded.data_through,"
                "training_records=excluded.training_records,validation_brier=excluded.validation_brier,"
                "validation_log_loss=excluded.validation_log_loss,validation_method=excluded.validation_method,"
                "artifact_uri=excluded.artifact_uri,active=excluded.active",
                (card.name, card.version, card.sport_key, card.target, card.trained_at,
                 card.data_through, card.training_records, card.validation_brier,
                 card.validation_log_loss, card.validation_method, artifact_uri, int(active)),
            )

    def save_forecast(
        self, event_key: str, sport_key: str, model_name: str, model_version: str,
        target: str, issued_at: str, probabilities: dict[str, float],
    ) -> None:
        from math import isclose, isfinite

        values = [float(value) for value in probabilities.values()]
        if not values or any(not isfinite(value) or value < 0 or value > 1 for value in values):
            raise ValueError("El pronóstico debe contener probabilidades válidas.")
        if not isclose(sum(values), 1.0, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError("Las probabilidades del pronóstico deben sumar 1.")
        with self._connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO model_forecasts(event_key,sport_key,model_name,model_version,"
                "target,issued_at,probabilities_json) VALUES(?,?,?,?,?,?,?)",
                (event_key, sport_key, model_name, model_version, target, issued_at,
                 json.dumps(probabilities, ensure_ascii=False, sort_keys=True)),
            )

    def save_entity_alias(
        self, source: str, external_entity_id: str, canonical_entity_id: str,
        display_name: str, entity_type: str, country_code: str | None = None,
    ) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO entity_aliases(source,external_entity_id,canonical_entity_id,display_name,entity_type,country_code) "
                "VALUES(?,?,?,?,?,?) ON CONFLICT(source,external_entity_id) DO UPDATE SET "
                "canonical_entity_id=excluded.canonical_entity_id,display_name=excluded.display_name,"
                "entity_type=excluded.entity_type,country_code=excluded.country_code",
                (source, external_entity_id, canonical_entity_id, display_name, entity_type, country_code),
            )

    def search_results(
        self, query: str, sport_key: str | None = None, limit: int = 20
    ) -> list[dict[str, Any]]:
        event_keys = [row["event_key"] for row in self.search_events(query, sport_key, limit=50)]
        if not event_keys:
            return []
        placeholders = ",".join("?" for _ in event_keys)
        with self._connect() as db:
            rows = db.execute(
                "SELECT event_key,sport_key,competition,event_date,participant_a,participant_b,"
                "score_a,score_b,outcome,source FROM final_results WHERE event_key IN ("
                + placeholders + ") ORDER BY event_date DESC LIMIT ?",
                [*event_keys, max(1, min(int(limit), 100))],
            ).fetchall()
        return [dict(row) for row in rows]

    def search_events(self, query: str, sport_key: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        from src.intelligence.contracts import normalize_label

        terms = normalize_label(query).split()
        if not terms:
            return []
        limit = max(1, min(int(limit), 50))
        with self._connect() as db:
            if self._fts_available:
                match_query = " AND ".join(f'"{term}"*' for term in terms)
                where = "event_search MATCH ?"
                params: list[Any] = [match_query]
                if sport_key:
                    sport_family = sport_key.split("_", 1)[0]
                    where += " AND event_search.sport_key IN (?, ?)"
                    params.extend((sport_key, sport_family))
                params.append(limit)
                try:
                    rows = db.execute(
                        "SELECT e.* FROM event_search JOIN events e USING(event_key) "
                        f"WHERE {where} ORDER BY event_search.rank LIMIT ?", params,
                    ).fetchall()
                except sqlite3.OperationalError:
                    rows = self._fallback_search(db, terms[0], sport_key, limit)
            else:
                rows = self._fallback_search(db, terms[0], sport_key, limit)
        return [dict(row) for row in rows]

    @staticmethod
    def _fallback_search(
        db: sqlite3.Connection, term: str, sport_key: str | None, limit: int
    ) -> list[sqlite3.Row]:
        token = f"%{term}%"
        where = "(lower(participant_a) LIKE ? OR lower(participant_b) LIKE ? OR lower(competition) LIKE ?)"
        params: list[Any] = [token, token, token]
        if sport_key:
            sport_family = sport_key.split("_", 1)[0]
            where += " AND sport_key IN (?, ?)"
            params.extend((sport_key, sport_family))
        params.append(limit)
        return db.execute(
            "SELECT * FROM events WHERE " + where + " ORDER BY scheduled_at DESC LIMIT ?", params
        ).fetchall()
