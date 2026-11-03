"""PULSE — InsideSports: servidor Flask para cuotas actuales y análisis de mercado efímero."""
from __future__ import annotations

import os
import re
import threading
import time
import unicodedata
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from src.api_client import OddsAPIClient, OddsAPIError

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)
DEMO_SPORT_GROUPS = ("Soccer", "Cricket", "Basketball", "Tennis", "Baseball")
SPORT_GROUP_LABELS = {
    "soccer": "Fútbol",
    "cricket": "Críquet",
    "basketball": "Baloncesto",
    "tennis": "Tenis",
    "baseball": "Béisbol",
}
CACHE_TTL_SECONDS = 60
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


def _catalog_sports() -> list[dict[str, Any]]:
    key = ("sports", "demo-five")
    cached = _cache_get(key, SPORTS_TTL_SECONDS)
    if cached is not None:
        return cached

    provider_sports = OddsAPIClient().obtener_deportes(todos=True)
    allowed_groups = {group.casefold() for group in DEMO_SPORT_GROUPS}
    catalog = [
        {
            "key": item.get("key"),
            "title": item.get("title"),
            "group": item.get("group"),
            "sport": SPORT_GROUP_LABELS.get(str(item.get("group", "")).casefold(), ""),
            "active": bool(item.get("active")),
        }
        for item in provider_sports
        if str(item.get("group", "")).casefold() in allowed_groups
        and item.get("key") and item.get("title")
    ]
    group_order = {group.casefold(): index for index, group in enumerate(DEMO_SPORT_GROUPS)}
    catalog.sort(key=lambda item: (
        group_order[str(item["group"]).casefold()],
        not item["active"],
        str(item["title"]).casefold(),
    ))
    _cache_set(key, catalog)
    return catalog


def _normalizar(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.casefold())
    return "".join(char for char in folded if unicodedata.category(char) != "Mn")


def _error(message: str, status: int):
    return jsonify({"error": message}), status


def _parse_markets(raw: str) -> list[str] | None:
    markets = [market.strip() for market in raw.split(",")]
    return markets if 1 <= len(markets) <= 3 and all(m in ALLOWED_MARKETS for m in markets) else None


def _get_events(
    sport_key: str, region: str, markets: list[str]
) -> tuple[list[dict[str, Any]], bool, dict[str, str]]:
    cache_key = ("events", sport_key, region, ",".join(markets))
    cached = _cache_get(cache_key, CACHE_TTL_SECONDS)
    if cached is not None:
        return cached["events"], True, cached.get("quota", {})

    client = OddsAPIClient()
    events_data = client.obtener_cuotas_evento(
        deporte=sport_key, region=region, mercados=",".join(markets)
    )
    quota = client.last_usage
    _cache_set(cache_key, {"events": events_data, "quota": quota})
    return events_data, False, quota


@app.get("/")
def home():
    return send_from_directory(ROOT, "index.html")


@app.get("/api/status")
def status():
    return jsonify({
        "provider": "The Odds API",
        "configured": bool(os.getenv("ODDS_API_KEY")),
        "mode": "live_ephemeral" if os.getenv("ODDS_API_KEY") else "needs_api_key",
        "persistent_history": False,
        "cache_seconds": CACHE_TTL_SECONDS,
        "sports": [SPORT_GROUP_LABELS[group.casefold()] for group in DEMO_SPORT_GROUPS],
    })


@app.get("/api/sports")
def sports():
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    try:
        catalog = _catalog_sports()
        counts = {
            SPORT_GROUP_LABELS[group.casefold()]: sum(
                item["group"].casefold() == group.casefold() for item in catalog
            )
            for group in DEMO_SPORT_GROUPS
        }
        return jsonify({
            "sports": catalog,
            "categories": [
                {"name": SPORT_GROUP_LABELS[group.casefold()], "leagues": counts[SPORT_GROUP_LABELS[group.casefold()]]}
                for group in DEMO_SPORT_GROUPS
            ],
            "source": "The Odds API",
            "persistent_history": False,
        })
    except OddsAPIError as exc:
        code = 503 if not os.getenv("ODDS_API_KEY") else 502
        return _error(str(exc), code)


@app.get("/api/events")
def events():
    if _rate_limited():
        return _error("Límite temporal de consultas alcanzado. Intenta en un minuto.", 429)
    sport_key = request.args.get("sport_key", "soccer_epl").strip().lower()
    region = request.args.get("region", "eu").strip().lower()
    markets = _parse_markets(request.args.get("markets", "h2h").strip().lower())
    if not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Deporte inválido.", 400)
    if region not in ALLOWED_REGIONS:
        return _error("Región no soportada.", 400)
    if markets is None:
        return _error("Mercado no soportado.", 400)

    try:
        selected = next((item for item in _catalog_sports() if item["key"] == sport_key), None)
        if selected is None:
            return _error("La competición no pertenece a los cinco deportes de esta demo.", 404)
        if not selected["active"]:
            return _error("La competición está fuera de temporada o no tiene cuotas activas ahora.", 409)
        data, cached, quota = _get_events(sport_key, region, markets)
        return jsonify({
            "sport_key": sport_key,
            "competition": selected["title"],
            "sport": selected["sport"],
            "events": data,
            "source": "The Odds API",
            "cached": cached,
            "cache_seconds": CACHE_TTL_SECONDS,
            "quota": quota,
            "persistent_history": False,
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
    markets = _parse_markets(request.args.get("markets", "h2h").strip().lower())
    if len(query) < 2 or len(query) > 80 or not re.fullmatch(r"[a-z0-9_]+", sport_key):
        return _error("Escribe al menos dos caracteres y revisa los parámetros de búsqueda.", 400)
    if region not in ALLOWED_REGIONS:
        return _error("Región no soportada.", 400)
    if markets is None:
        return _error("Mercado no soportado.", 400)

    try:
        selected = next((item for item in _catalog_sports() if item["key"] == sport_key), None)
        if selected is None:
            return _error("La competición no pertenece a los cinco deportes de esta demo.", 404)
        if not selected["active"]:
            return _error("La competición está fuera de temporada o no tiene cuotas activas ahora.", 409)
        data, cached, quota = _get_events(sport_key, region, markets)
        term = _normalizar(query)
        matches = [
            event for event in data
            if term in _normalizar(" ".join(
                str(event.get(field, ""))
                for field in ("nombre_evento", "liga", "local", "visitante", "deporte")
            ))
        ]
        return jsonify({
            "query": query,
            "sport_key": sport_key,
            "events": matches[:20],
            "source": "The Odds API",
            "cached": cached,
            "cache_seconds": CACHE_TTL_SECONDS,
            "quota": quota,
            "persistent_history": False,
            "probability_note": "Referencia de mercado sin margen; no pronóstico independiente.",
        })
    except OddsAPIError as exc:
        code = 503 if not os.getenv("ODDS_API_KEY") else 502
        return _error(str(exc), code)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=False)
