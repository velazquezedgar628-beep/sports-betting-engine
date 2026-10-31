import unittest

from src.analytics import (
    calcular_criterio_kelly,
    calcular_ev,
    calcular_probabilidades_consenso,
    calcular_probabilidades_sin_vig,
    evaluar_mercado,
    estimar_probabilidades_poisson,
)
from src.api_client import normalizar_eventos_odds


class AnalyticsTests(unittest.TestCase):
    def test_poisson_probabilities_sum_to_one_with_tail_beyond_five(self):
        probabilities = estimar_probabilidades_poisson(4.2, 1.4)
        self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=12)
        # The dynamic tail includes outcomes above the old fixed 0..5 score grid.
        fixed = estimar_probabilidades_poisson(4.2, 1.4, max_score=5)
        self.assertAlmostEqual(sum(fixed.values()), 1.0, places=12)
        self.assertGreater(probabilities["home_win"], fixed["home_win"])

    def test_equal_poisson_rates_give_equal_win_probabilities(self):
        probabilities = estimar_probabilidades_poisson(2.5, 2.5)
        self.assertAlmostEqual(probabilities["home_win"], probabilities["away_win"], places=12)
        self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=12)

    def test_no_vig_probabilities_are_normalized(self):
        probabilities = calcular_probabilidades_sin_vig(
            {"local": 2.1, "empate": 3.6, "visitante": 3.2}
        )
        self.assertAlmostEqual(sum(probabilities.values()), 1.0, places=12)

    def test_consensus_uses_median_of_no_vig_books(self):
        consensus = calcular_probabilidades_consenso(
            {
                "a": {"local": 2.1, "empate": 3.4, "visitante": 3.5},
                "b": {"local": 2.3, "empate": 3.5, "visitante": 3.2},
            }
        )
        self.assertAlmostEqual(sum(consensus.values()), 1.0, places=12)
        self.assertGreater(consensus["local"], consensus["visitante"])

    def test_ev_is_net_return_per_unit(self):
        self.assertAlmostEqual(calcular_ev(0.55, 2.0), 0.10, places=12)
        self.assertAlmostEqual(calcular_ev(0.0, 2.0), -1.0, places=12)

    def test_minimum_ev_and_kelly_cap_are_applied(self):
        below = evaluar_mercado("A vs B", "A", 0.505, 2.0, min_ev=0.02)
        self.assertFalse(below["es_rentable"])
        self.assertEqual(below["stake_recomendado_pct"], 0.0)
        above = evaluar_mercado("A vs B", "A", 0.55, 2.0, min_ev=0.02)
        self.assertTrue(above["es_rentable"])
        self.assertEqual(above["stake_recomendado_pct"], 2.0)
        self.assertEqual(calcular_criterio_kelly(0.55, 2.0), 2.0)

    def test_bad_probabilities_and_odds_are_rejected(self):
        for p, odds in [(-0.1, 2.0), (1.1, 2.0), (0.5, 1.0)]:
            with self.subTest(p=p, odds=odds), self.assertRaises(ValueError):
                calcular_ev(p, odds)

    def test_api_normalizer_uses_other_books_for_probability_reference(self):
        payload = [
            {
                "id": "event-1",
                "sport_key": "soccer_epl",
                "home_team": "Home",
                "away_team": "Away",
                "commence_time": "2026-10-30T20:00:00Z",
                "bookmakers": [
                    {
                        "key": "book-a",
                        "title": "Book A",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home", "price": 2.0},
                                    {"name": "Draw", "price": 3.4},
                                    {"name": "Away", "price": 3.8},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "book-b",
                        "title": "Book B",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home", "price": 2.2},
                                    {"name": "Draw", "price": 3.5},
                                    {"name": "Away", "price": 3.4},
                                ],
                            }
                        ],
                    },
                ],
            }
        ]
        events = normalizar_eventos_odds(payload)
        self.assertEqual(len(events), 1)
        self.assertEqual(len(events[0]["mercados"]), 6)
        book_a_home = next(
            market for market in events[0]["mercados"]
            if market["casa_key"] == "book-a" and market["opcion_key"] == "Home"
        )
        other_book_fair = calcular_probabilidades_sin_vig(
            {"Home": 2.2, "Draw": 3.5, "Away": 3.4}
        )
        self.assertAlmostEqual(
            book_a_home["probabilidad_estimada"], other_book_fair["Home"], places=12
        )

    def test_single_book_does_not_claim_a_comparison_signal(self):
        payload = [
            {
                "id": "event-1",
                "sport_key": "soccer_epl",
                "home_team": "Home",
                "away_team": "Away",
                "bookmakers": [
                    {
                        "key": "book-a",
                        "title": "Book A",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home", "price": 2.0},
                                    {"name": "Away", "price": 2.0},
                                ],
                            }
                        ],
                    }
                ],
            }
        ]
        events = normalizar_eventos_odds(payload)
        self.assertEqual(events[0]["mercados"], [])


if __name__ == "__main__":
    unittest.main()
