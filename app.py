"""Servidor web ligero que mantiene la clave de The Odds API en el servidor."""
from __future__ import annotations

import os
import re
import sqlite3
import threading
import time
import unicodedata
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from src.api_client import OddsAPIClient, OddsAPIError
from src.intelligence.store import IntelligenceStore
from src.intelligence.sources import odds_event_to_record
from src.intelligence.trends import TrendAnalyzer
from src.intelligence.contracts import utc_now

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)
CACHE_TTL_SECONDS = 300
SPORTS_TTL_SECONDS = 3600
MAX_REQUESTS_PER_MINUTE = 24
ALLOWED_REGIONS = {"us", "us2", "uk", "eu", "au"}
ALLOWED_MARKETS = {"h2h", "spreads", "totals"}
_cache: dict[tuple[str, ...], tuple[float, Any]] = {}
_requests: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def _cache_get(key: tuple[str, ...], ttl: int) -> Any | None:
    with _lock:
        item = _cache.get(key)
        if item and time.time() - item[0] < ttl:
            return item[1]
        _cache.pop(key, None)
    return None


def _cache_set(key: tuple[str, ...], value: Any) -> None:
    with _lock:
        _cache[key] = (time.time(), value)


def _rate_limited() -> bool:
    now = time.time()
    address = request.remote_addr or "unknown"
    with _lock:
        recent = _requests[address]
        while recent and now - recent[0] >= 60:
            recent.popleft()
        if len(recent) >= MAX_REQUESTS_PER_MINUTE:
            return True
        recent.append(now)
    return False


def _active_sports() -> list[dict[str, Any]]:
    key = ("sports",)
    cached = _cache_get(key, SPORTS_TTL_SECONDS)
    if cached is not None:
        return cached
    sports = OddsAPIClient().obtener_deportes()
    active = [
        {"key": item.get("key"), "title": item.get("title"), "group": item.get("group")}
        for item in sports
        if item.get("active") and item.get("key") and item.get("title")
    ]
    _cache_set(key, active)
    return active


def _normalizar(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.casefold())
    return "".join(char for char in folded if unicodedata.category(char) != "Mn")


def _error(message: str, status: int):
    return jsonify({"error": message}), status


@lru_cache(maxsize=1)
def _intelligence_store() -> IntelligenceStore:
    return IntelligenceStore()


def _capture_odds_snapshot(sport_key: str, events_data: list[dict[str, Any]]) -> None:
    """Guarda una respuesta fresca sin interrumpir la consulta si falla el índice."""
    try:
        store = _intelligence_store()
        records = [odds_event_to_record(event, sport_key) for event in events_data]
        run_id = store.start_run("the_odds_api", utc_now())
        try:
            store.ingest_batch(records)
            store.finish_run(run_id, "success", len(records), None)
        except (OSError, sqlite3.Error, ValueError) as exc:
            store.finish_run(run_id, "error", 0, str(exc)[:1000])
            raise
    except (OSError, sqlite3.Error, ValueError):
        app.logger.exception("No se pudo guardar el snapshot de cuotas.")


@app.get("/")
def home():
    return send_from_directory(ROOT, "index.html")


@app.get("/api/status")
def status():
    return jsonify({
        "provider": "The Odds API",
        "configured": bool(os.getenv("ODDS_API_KEY")),
        "mode": "live" if os.getenv("ODDS_API_KEY") else "needs_api_key",
    })


@app.get("/api/intelligence/overview")
def intelligence_overview():
    """Cobertura indexada, snapshots, históricos y salud de las fuentes."""
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    try:
        return jsonify(_intelligence_store().overview())
    except (OSError, sqlite3.Error, ValueError) as exc:
        return _error(f"No se pudo consultar el índice deportivo: {exc}", 503)


@app.get("/api/intelligence/trends")
def intelligence_trends():
    """Devuelve movimientos observados de cuota con trazabilidad temporal."""
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    try:
        hours = int(request.args.get("hours", "24"))
        limit = int(request.args.get("limit", "25"))
    except ValueError:
        return _error("hours y limit deben ser números enteros.", 400)
    sport_key = request.args.get("sport_key", "").strip().lower() or None
    try:
        signals = TrendAnalyzer(_intelligence_store()).market_movements(
            hours=hours, sport_key=sport_key, limit=limit
        )
        return jsonify({
            "signals": signals,
            "count": len(signals),
            "window_hours": hours,
            "sport_key": sport_key,
            "interpretation": "Movimientos descriptivos de cuotas observadas; no son pronósticos independientes.",
        })
    except ValueError as exc:
        return _error(str(exc), 400)
    except (OSError, sqlite3.Error) as exc:
        return _error(f"No se pudo consultar el índice deportivo: {exc}", 503)


@app.get("/api/intelligence/search")
def intelligence_search():
    """Busca en el índice local de eventos y resultados ya ingeridos."""
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    query = request.args.get("q", "").strip()
    if len(query) < 2 or len(query) > 100:
        return _error("La búsqueda debe tener entre 2 y 100 caracteres.", 400)
    try:
        limit = int(request.args.get("limit", "20"))
    except ValueError:
        return _error("limit debe ser un número entero.", 400)
    sport_key = request.args.get("sport_key", "").strip().lower() or None
    if sport_key and not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Deporte inválido.", 400)
    try:
        results = _intelligence_store().search_events(query, sport_key, limit)
        return jsonify({"query": query, "count": len(results), "events": results,
                        "source": "índice local; solo contenido previamente ingerido"})
    except (OSError, sqlite3.Error, ValueError) as exc:
        return _error(f"No se pudo consultar el índice deportivo: {exc}", 503)


@app.get("/api/intelligence/history")
def intelligence_history():
    """Consulta resultados históricos ya indexados para equipos o participantes."""
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    query = request.args.get("q", "").strip()
    if len(query) < 2 or len(query) > 100:
        return _error("La búsqueda debe tener entre 2 y 100 caracteres.", 400)
    try:
        limit = int(request.args.get("limit", "20"))
    except ValueError:
        return _error("limit debe ser un número entero.", 400)
    sport_key = request.args.get("sport_key", "").strip().lower() or None
    if sport_key and not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Deporte inválido.", 400)
    try:
        results = _intelligence_store().search_results(query, sport_key, limit)
        return jsonify({"query": query, "count": len(results), "results": results,
                        "source": "resultados históricos ingeridos"})
    except (OSError, sqlite3.Error, ValueError) as exc:
        return _error(f"No se pudo consultar el histórico deportivo: {exc}", 503)


@app.get("/api/sports")
def sports():
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    try:
        return jsonify({"sports": _active_sports(), "source": "The Odds API"})
    except OddsAPIError as exc:
        code = 503 if not os.getenv("ODDS_API_KEY") else 502
        return _error(str(exc), code)


@app.get("/api/events")
def events():
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    sport_key = request.args.get("sport_key", "soccer_epl").strip().lower()
    region = request.args.get("region", "eu").strip().lower()
    markets = request.args.get("markets", "h2h").strip().lower()

    if not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Deporte inválido.", 400)
    if region not in ALLOWED_REGIONS:
        return _error("Región no soportada.", 400)
    market_list = [market.strip() for market in markets.split(",")]
    if not market_list or len(market_list) > 3 or any(m not in ALLOWED_MARKETS for m in market_list):
        return _error("Mercado no soportado.", 400)

    try:
        available = _active_sports()
        if sport_key not in {item["key"] for item in available}:
            return _error("Ese deporte o torneo no está activo en la fuente.", 404)
        cache_key = ("events", sport_key, region, ",".join(market_list))
        data = _cache_get(cache_key, CACHE_TTL_SECONDS)
        cached = data is not None
        if data is None:
            data = OddsAPIClient().obtener_cuotas_evento(
                deporte=sport_key, region=region, mercados=",".join(market_list)
            )
            _cache_set(cache_key, data)
            _capture_odds_snapshot(sport_key, data)
        return jsonify({
            "sport_key": sport_key,
            "events": data,
            "source": "The Odds API",
            "cached": cached,
            "cache_seconds": CACHE_TTL_SECONDS,
        })
    except OddsAPIError as exc:
        code = 503 if not os.getenv("ODDS_API_KEY") else 502
        return _error(str(exc), code)


@app.get("/api/search")
def search():
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)

    query = request.args.get("q", "").strip()
    sport_key = request.args.get("sport_key", "soccer_epl").strip().lower()
    region = request.args.get("region", "eu").strip().lower()
    markets = request.args.get("markets", "h2h").strip().lower()

    if len(query) < 2:
        return _error("Escribe al menos dos caracteres para buscar.", 400)
    if len(query) > 80 or not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Parámetros de búsqueda inválidos.", 400)
    if region not in ALLOWED_REGIONS:
        return _error("Región no soportada.", 400)
    market_list = [market.strip() for market in markets.split(",")]
    if not market_list or len(market_list) > 3 or any(m not in ALLOWED_MARKETS for m in market_list):
        return _error("Mercado no soportado.", 400)

    try:
        available = _active_sports()
        if sport_key not in {item["key"] for item in available}:
            return _error("Ese deporte o torneo no está activo en la fuente.", 404)

        cache_key = ("events", sport_key, region, ",".join(market_list))
        events = _cache_get(cache_key, CACHE_TTL_SECONDS)
        if events is None:
            events = OddsAPIClient().obtener_cuotas_evento(
                deporte=sport_key, region=region, mercados=",".join(market_list)
            )
            _cache_set(cache_key, events)
            _capture_odds_snapshot(sport_key, events)

        term = _normalizar(query)
        matches = [
            event for event in events
            if term in _normalizar(
                " ".join(str(event.get(field, "")) for field in
                         ("nombre_evento", "liga", "local", "visitante", "deporte"))
            )
        ]
        return jsonify({
            "query": query,
            "sport_key": sport_key,
            "events": matches[:20],
            "source": "The Odds API",
            "cached_seconds": CACHE_TTL_SECONDS,
            "probability_note": "Referencia de mercado sin margen; no pronóstico independiente.",
        })
    except OddsAPIError as exc:
        code = 503 if not os.getenv("ODDS_API_KEY") else 502
        return _error(str(exc), code)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=False)
