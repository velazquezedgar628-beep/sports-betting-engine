"""Adaptadores iniciales; cada proveedor se transforma al mismo contrato."""
from __future__ import annotations

import hashlib
from typing import Any, Iterable

from src.api_client import OddsAPIClient
from src.ingestion.football_data import descargar_temporada
from src.intelligence.contracts import SourceRecord, canonical_event_key, utc_now


def odds_event_to_record(event: dict[str, Any], sport_key: str, observed_at: str | None = None) -> SourceRecord:
    observed_at = observed_at or utc_now()
    date = str(event.get("inicio") or "")
    event_key = canonical_event_key(
        sport_key, date, str(event.get("local") or ""), str(event.get("visitante") or "")
    )
    external_id = str(event.get("id") or event_key)
    return SourceRecord(
        source=OddsApiSource.name, kind="odds_event", external_id=external_id,
        observed_at=observed_at, sport_key=sport_key,
        competition=str(event.get("liga") or ""), event_key=event_key, payload=event,
    )


class OddsApiSource:
    name = "the_odds_api"

    def __init__(self, client: OddsAPIClient | None = None) -> None:
        self.client = client or OddsAPIClient()

    def fetch(self, sport_key: str = "soccer_epl", region: str = "eu", markets: str = "h2h") -> Iterable[SourceRecord]:
        observed_at = utc_now()
        for event in self.client.obtener_cuotas_evento(sport_key, region, markets):
            yield odds_event_to_record(event, sport_key, observed_at)


class FootballDataSource:
    """Resultados históricos de football-data.co.uk, cuando la temporada está disponible."""
    name = "football_data"

    def fetch(
        self, league_code: str = "E0", season_code: str = "2526",
        output_dir: str = "data/raw/football_data",
    ) -> Iterable[SourceRecord]:
        import pandas as pd

        frame = descargar_temporada(league_code, season_code, output_dir)
        observed_at = utc_now()
        for _, row in frame.iterrows():
            home, away = row.get("HomeTeam"), row.get("AwayTeam")
            home_goals, away_goals = row.get("FTHG"), row.get("FTAG")
            if any(value is None or str(value).strip().casefold() in {"", "nan", "none"}
                   for value in (home, away, home_goals, away_goals)):
                continue
            try:
                date_value = row.get("Date")
                parsed_date = pd.to_datetime(date_value, dayfirst=True, errors="coerce")
                if pd.isna(parsed_date):
                    continue
                event_date = parsed_date.strftime("%Y-%m-%d")
                home_score, away_score = int(home_goals), int(away_goals)
            except (TypeError, ValueError, OverflowError):
                continue
            event_key = canonical_event_key("soccer", event_date, str(home), str(away))
            external_id = hashlib.sha256(
                f"{league_code}|{season_code}|{event_date}|{home}|{away}".encode("utf-8")
            ).hexdigest()[:32]
            payload: dict[str, Any] = {
                "event_date": event_date,
                "participant_a": str(home), "participant_b": str(away),
                "score_a": home_score, "score_b": away_score,
                "outcome": "A" if home_score > away_score else "B" if away_score > home_score else "draw",
                "league_code": league_code, "season_code": season_code,
            }
            yield SourceRecord(
                source=self.name, kind="final_result", external_id=external_id,
                observed_at=observed_at, sport_key="soccer", competition=league_code,
                event_key=event_key, payload=payload,
            )
