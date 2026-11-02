"""Señales descriptivas sobre movimientos observados, sin venderlas como predicción."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from src.intelligence.store import IntelligenceStore


class TrendAnalyzer:
    def __init__(self, store: IntelligenceStore, minimum_probability_shift: float = 0.005) -> None:
        self.store = store
        self.minimum_probability_shift = minimum_probability_shift

    def market_movements(
        self, hours: int = 24, sport_key: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        if not 1 <= int(hours) <= 24 * 30:
            raise ValueError("hours debe estar entre 1 y 720.")
        if not 1 <= int(limit) <= 100:
            raise ValueError("limit debe estar entre 1 y 100.")
        rows = self.store.fetch_quotes(int(hours), sport_key)
        grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[(row["event_key"], row["source"], row["bookmaker_key"], row["market_key"],
                     row["selection_key"], row["line"])].append(row)

        signals: list[dict[str, Any]] = []
        for history in grouped.values():
            if len(history) < 2:
                continue
            first, latest = history[0], history[-1]
            old_odds, new_odds = float(first["decimal_odds"]), float(latest["decimal_odds"])
            old_probability, new_probability = 1 / old_odds, 1 / new_odds
            shift = new_probability - old_probability
            if abs(shift) < self.minimum_probability_shift:
                continue
            signals.append({
                "event_key": latest["event_key"], "sport_key": latest["sport_key"],
                "competition": latest["competition"], "event": " vs ".join(
                    filter(None, (latest["participant_a"], latest["participant_b"]))
                ),
                "source": latest["source"], "bookmaker": latest["bookmaker_key"], "market": latest["market_key"],
                "selection": latest["selection_key"], "line": latest["line"],
                "first_seen_at": first["captured_at"], "last_seen_at": latest["captured_at"],
                "observations": len(history), "opening_odds": old_odds, "latest_odds": new_odds,
                "odds_change_pct": (new_odds / old_odds - 1) * 100,
                "implied_probability_change_pp": shift * 100,
                "direction": "sube" if shift > 0 else "baja",
                "interpretation": "Movimiento descriptivo de cuota; no es una probabilidad propia ni una recomendación.",
            })
        signals.sort(key=lambda item: abs(item["implied_probability_change_pp"]), reverse=True)
        return signals[:int(limit)]
