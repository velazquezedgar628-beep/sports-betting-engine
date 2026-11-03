"""Cliente The Odds API v4 y normalización multi-deporte de cuotas."""
from __future__ import annotations

import os
from typing import Any

import requests

from config import CONFIG
from src.analytics import calcular_probabilidades_consenso


class OddsAPIError(RuntimeError):
    """Error de configuración, transporte o respuesta del proveedor."""


def _line_signature(market_key: str, outcomes: list[dict[str, Any]]) -> tuple[Any, ...]:
    selections = []
    for outcome in outcomes:
        name = str(outcome.get("name", "")).strip().casefold()
        point = outcome.get("point")
        try:
            normalized_point = round(float(point), 4) if point is not None else None
        except (TypeError, ValueError):
            normalized_point = None
        selections.append((name, normalized_point))
    return market_key, tuple(sorted(selections))


def normalizar_eventos_odds(
    payload: Any, sport_title: str | None = None
) -> list[dict[str, Any]]:
    """Normaliza mercados actuales devueltos por el endpoint /odds."""
    if not isinstance(payload, list):
        raise OddsAPIError("La respuesta del proveedor no es una lista de eventos.")

    events: list[dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict):
            continue
        sport_key = raw.get("sport_key", "")
        title = raw.get("sport_title") or sport_title or sport_key or "Deporte"
        home, away = raw.get("home_team"), raw.get("away_team")
        if not home or not away:
            continue

        # market group -> bookmaker -> quotes for one identical line.
        groups: dict[tuple[Any, ...], dict[str, Any]] = {}
        for bookmaker in raw.get("bookmakers", []):
            if not isinstance(bookmaker, dict):
                continue
            bookmaker_key = bookmaker.get("key")
            if not bookmaker_key:
                continue
            for source_market in bookmaker.get("markets", []):
                if not isinstance(source_market, dict):
                    continue
                market_key = source_market.get("key")
                outcomes = source_market.get("outcomes", [])
                if not market_key or not isinstance(outcomes, list) or len(outcomes) < 2:
                    continue

                parsed: dict[str, tuple[str, float, float | None]] = {}
                for outcome in outcomes:
                    if not isinstance(outcome, dict) or not outcome.get("name"):
                        continue
                    try:
                        price = float(outcome.get("price"))
                    except (TypeError, ValueError):
                        continue
                    if price <= 1:
                        continue
                    name = str(outcome["name"]).strip()
                    point_value = outcome.get("point")
                    try:
                        point = float(point_value) if point_value is not None else None
                    except (TypeError, ValueError):
                        continue
                    outcome_key = f"{name}|{point:g}" if point is not None else name
                    parsed[outcome_key] = (name, price, point)
                if len(parsed) < 2:
                    continue

                signature = _line_signature(
                    str(market_key),
                    [
                        {"name": item[0], "point": item[2]}
                        for item in parsed.values()
                    ],
                )
                group = groups.setdefault(
                    signature,
                    {
                        "market_key": str(market_key),
                        "outcomes": {
                            key: {"nombre": value[0], "point": value[2]}
                            for key, value in parsed.items()
                        },
                        "books": {},
                    },
                )
                group["books"][bookmaker_key] = {
                    "title": bookmaker.get("title", bookmaker_key),
                    "odds": {key: value[1] for key, value in parsed.items()},
                }

        markets: list[dict[str, Any]] = []
        for group in groups.values():
            all_books = group["books"]
            for bookmaker_key, bookmaker_data in all_books.items():
                alternatives = {
                    key: data["odds"]
                    for key, data in all_books.items()
                    if key != bookmaker_key
                    and set(data["odds"]) == set(bookmaker_data["odds"])
                }
                if not alternatives:
                    continue
                try:
                    consensus = calcular_probabilidades_consenso(alternatives)
                except ValueError:
                    continue

                for outcome_key, price in bookmaker_data["odds"].items():
                    item = group["outcomes"][outcome_key]
                    markets.append(
                        {
                            "tipo_mercado": group["market_key"],
                            "linea": item["point"],
                            "opcion_key": outcome_key,
                            "opcion_nombre": item["nombre"],
                            "cuota_ofrecida": price,
                            "casa_apuestas": bookmaker_data["title"],
                            "casa_key": bookmaker_key,
                            "probabilidad_estimada": consensus[outcome_key],
                            "probabilidad_origen": (
                                "consenso_sin_vig_excluye_casa"
                            ),
                        }
                    )

        events.append(
            {
                "id": raw.get("id"),
                "deporte": sport_key,
                "liga": title,
                "pais": "No informado por el proveedor",
                "nombre_evento": f"{home} vs {away}",
                "local": home,
                "visitante": away,
                "inicio": raw.get("commence_time"),
                "fuente": "The Odds API",
                "tipo_probabilidad": (
                    "consenso de mercado sin margen; no pronóstico independiente"
                ),
                "mercados": markets,
            }
        )
    return events


class OddsAPIClient:
    """Cliente HTTP para fixtures y cuotas actuales de The Odds API v4."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: int | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv(CONFIG["odds_api"]["api_key_env"])
        self.base_url = (base_url or CONFIG["odds_api"]["base_url"]).rstrip("/")
        self.timeout = timeout or CONFIG["odds_api"]["timeout_seconds"]
        self.session = session or requests.Session()
        self.last_usage: dict[str, str] = {}

    def _get(self, endpoint: str, params: dict[str, str] | None = None) -> Any:
        if not self.api_key:
            raise OddsAPIError(
                "Falta ODDS_API_KEY. Define la clave en una variable de entorno local."
            )
        query = {"apiKey": self.api_key, **(params or {})}
        try:
            response = self.session.get(
                f"{self.base_url}/{endpoint.lstrip('/')}",
                params=query,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise OddsAPIError(f"No se pudo conectar con The Odds API: {exc}") from exc

        self.last_usage = {
            key: value
            for key, value in {
                "remaining": response.headers.get("x-requests-remaining"),
                "used": response.headers.get("x-requests-used"),
                "last": response.headers.get("x-requests-last"),
            }.items()
            if value is not None
        }
        if response.status_code >= 400:
            detail = response.text[:400].strip()
            raise OddsAPIError(
                f"The Odds API respondió HTTP {response.status_code}: {detail}"
            )
        try:
            return response.json()
        except ValueError as exc:
            raise OddsAPIError("The Odds API devolvió una respuesta JSON inválida.") from exc

    def obtener_deportes(self, todos: bool = False) -> list[dict[str, Any]]:
        params = {"all": "true"} if todos else None
        payload = self._get("/sports", params)
        if not isinstance(payload, list):
            raise OddsAPIError("La lista de deportes recibida no tiene el formato esperado.")
        return payload

    def obtener_cuotas_evento(
        self,
        deporte: str | None = None,
        region: str | None = None,
        mercados: str | None = None,
    ) -> list[dict[str, Any]]:
        sport = deporte or CONFIG["odds_api"]["sport_key"]
        bookmaker_region = region or CONFIG["odds_api"]["region"]
        market = mercados or CONFIG["odds_api"]["market"]
        payload = self._get(
            f"/sports/{sport}/odds",
            {
                "regions": bookmaker_region,
                "markets": market,
                "oddsFormat": "decimal",
                "dateFormat": "iso",
            },
        )
        return normalizar_eventos_odds(payload, sport_title=sport)


def descargar_y_normalizar(
    deporte: str | None = None,
    region: str | None = None,
    mercados: str | None = None,
) -> list[dict[str, Any]]:
    return OddsAPIClient().obtener_cuotas_evento(deporte, region, mercados)
