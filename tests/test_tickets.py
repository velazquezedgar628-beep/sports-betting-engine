import unittest

from src.analytics import (
    calcular_probabilidades_sin_vig,
    calcular_probabilidad_implicita,
)
from src.api_client import normalizar_eventos_odds
from src.tickets import evaluar_ticket


class TicketTests(unittest.TestCase):
    def test_single_leg_uses_probability_and_offered_price_for_ev(self):
        result = evaluar_ticket(
            [{"deporte": "tenis", "cuota_decimal": 2.0, "probabilidad_estimada": 0.55}],
            cuota_ticket=2.1,
        )
        self.assertAlmostEqual(result["probabilidad_estimada_del_ticket"], 0.55)
        self.assertAlmostEqual(result["ev_estimado"], 0.155)
        self.assertAlmostEqual(result["probabilidad_implicita_bruta_del_ticket"], 1 / 2.1)

    def test_independent_legs_multiply_probabilities_and_odds(self):
        result = evaluar_ticket(
            [
                {"deporte": "futbol", "event_id": "e1", "cuota_decimal": 2.0, "probabilidad_estimada": 0.6},
                {"deporte": "tenis", "event_id": "e2", "cuota_decimal": 1.5, "probabilidad_estimada": 0.8},
            ]
        )
        self.assertAlmostEqual(result["cuota_combinada"], 3.0)
        self.assertAlmostEqual(result["probabilidad_estimada_del_ticket"], 0.48)
        self.assertTrue(result["asume_independencia"])

    def test_same_event_requires_joint_probability(self):
        selections = [
            {"event_id": "match-1", "cuota_decimal": 1.8, "probabilidad_estimada": 0.6},
            {"event_id": "match-1", "cuota_decimal": 2.0, "probabilidad_estimada": 0.5},
        ]
        result = evaluar_ticket(selections)
        self.assertIsNone(result["probabilidad_estimada_del_ticket"])
        self.assertIsNone(result["ev_estimado"])
        joint = evaluar_ticket(selections, probabilidad_conjunta=0.3)
        self.assertAlmostEqual(joint["probabilidad_estimada_del_ticket"], 0.3)

    def test_invalid_prices_and_probabilities_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluar_ticket([{"cuota_decimal": 1.0, "probabilidad_estimada": 0.5}])
        with self.assertRaises(ValueError):
            evaluar_ticket([{"cuota_decimal": 2.0, "probabilidad_estimada": 1.2}])

    def test_multi_leg_ticket_needs_event_ids_before_assuming_independence(self):
        result = evaluar_ticket(
            [
                {"cuota_decimal": 2.0, "probabilidad_estimada": 0.6},
                {"cuota_decimal": 2.0, "probabilidad_estimada": 0.6},
            ]
        )
        self.assertIsNone(result["probabilidad_estimada_del_ticket"])
        self.assertFalse(result["asume_independencia"])

    def test_each_leg_probability_is_validated_individually(self):
        with self.assertRaises(ValueError):
            evaluar_ticket(
                [
                    {"event_id": "a", "cuota_decimal": 2.0, "probabilidad_estimada": 1.5},
                    {"event_id": "b", "cuota_decimal": 2.0, "probabilidad_estimada": 0.5},
                ]
            )

    def test_no_vig_and_implied_probabilities_generalize_to_market_sizes(self):
        two_way = calcular_probabilidades_sin_vig({"Yes": 1.9, "No": 1.9})
        three_way = calcular_probabilidades_sin_vig({"H": 2.1, "D": 3.6, "A": 3.2})
        self.assertAlmostEqual(sum(two_way.values()), 1.0)
        self.assertAlmostEqual(sum(three_way.values()), 1.0)
        self.assertAlmostEqual(calcular_probabilidad_implicita(4.0), 0.25)

    def test_multiple_sports_and_featured_markets_are_normalized_generically(self):
        outcome_sets = {
            "h2h": [
                {"name": "Home", "price": 2.0},
                {"name": "Away", "price": 2.0},
            ],
            "spreads": [
                {"name": "Home", "price": 1.9, "point": -3.5},
                {"name": "Away", "price": 1.9, "point": 3.5},
            ],
            "totals": [
                {"name": "Over", "price": 1.9, "point": 220.5},
                {"name": "Under", "price": 1.9, "point": 220.5},
            ],
        }
        event = {
            "id": "basketball-game",
            "sport_key": "basketball_nba",
            "sport_title": "NBA",
            "home_team": "Home",
            "away_team": "Away",
            "bookmakers": [],
        }
        for book_key in ("book-a", "book-b"):
            event["bookmakers"].append(
                {
                    "key": book_key,
                    "title": book_key,
                    "markets": [
                        {"key": key, "outcomes": outcomes}
                        for key, outcomes in outcome_sets.items()
                    ],
                }
            )
        events = normalizar_eventos_odds([event])
        self.assertEqual(len(events), 1)
        self.assertEqual({item["tipo_mercado"] for item in events[0]["mercados"]}, {"h2h", "spreads", "totals"})
        self.assertEqual(len(events[0]["mercados"]), 12)
        self.assertTrue(all(item["probabilidad_estimada"] == 0.5 for item in events[0]["mercados"]))


if __name__ == "__main__":
    unittest.main()
