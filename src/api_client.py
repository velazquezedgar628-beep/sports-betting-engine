"""Cliente The Odds API v4 y normalización de eventos/cuotas.

La referencia de probabilidad para cada cuota se calcula con el consenso sin
margen de los demás operadores disponibles para el mismo evento y mercado.
"""
from __future__ import annotations

import os
from typing import Any

import requests

from config import CONFIG
from src.analytics import calcular_probabilidades_consenso


class OddsAPIError(RuntimeError):
    """Error de configuración, transporte o respuesta del proveedor."""


def normalizar_eventos_odds(payload: Any, sport_title: str | None = None) -> list[dict[str, Any]]:
    """Normaliza la respuesta del endpoint /odds de The Odds API."""
    if not isinstance(payload, list):
        raise OddsAPIError("La respuesta del proveedor no es una lista de eventos.")

    events: list[dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict):
            continue
        sport_key = raw.get("sport_key", "")
        title = sport_title or raw.get("sport_title") or sport_key or "Deporte"
        home = raw.get("home_team")
        away = raw.get("away_team")
        if not home or not away:
            continue

        book_odds: dict[str, dict[str, float]] = {}
        book_titles: dict[str, str] = {}
        for bookmaker in raw.get("bookmakers", []):
            if not isinstance(bookmaker, dict):
                continue
            bookmaker_key = bookmaker.get("key")
            if not bookmaker_key:
                continue
            market = next(
                (
                    item for item in bookmaker.get("markets", [])
                    if item.get("key") == "h2h"
                ),
                None,
            )
            if not market:
                continue
            outcomes: dict[str, float] = {}
            for outcome in market.get("outcomes", []):
                if not isinstance(outcome, dict):
                    continue
                name, price = outcome.get("name"), outcome.get("price")
                if not name:
                    continue
                try:
                    value = float(price)
                except (TypeError, ValueError):
                    continue
                if value > 1:
                    outcomes[str(name)] = value
            if len(outcomes) >= 2:
                book_odds[bookmaker_key] = outcomes
                book_titles[bookmaker_key] = bookmaker.get("title", bookmaker_key)

        markets: list[dict[str, Any]] = []
        for bookmaker_key, outcomes in book_odds.items():
            alternatives = {
                key: odds
                for key, odds in book_odds.items()
                if key != bookmaker_key and set(odds) == set(outcomes)
            }
            if not alternatives:
                # Sin otra casa para comparar, no se presenta EV relativo.
                continue
            try:
                consensus = calcular_probabilidades_consenso(alternatives)
            except ValueError:
                continue

            for selection, price in outcomes.items():
                probability = consensus.get(selection)
                if probability is None:
                    continue
                markets.append(
                    {
                        "opcion_key": selection,
                        "opcion_nombre": selection,
                        "cuota_ofrecida": price,
                        "casa_apuestas": book_titles[bookmaker_key],
                        "casa_key": bookmaker_key,
                        "probabilidad_estimada": probability,
                        "probabilidad_origen": "consenso_sin_vig_excluye_casa",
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
                "tipo_probabilidad": "consenso de mercado sin margen; no pronóstico independiente",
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
