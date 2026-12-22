import unittest

from app.services.decision import (
    Perishability,
    Recommendation,
    SellHoldInputs,
    evaluate_sell_hold,
)


class SellHoldTest(unittest.TestCase):
    def test_sell_now_when_even_upper_bound_loses(self) -> None:
        result = evaluate_sell_hold(
            SellHoldInputs(
                quantity_quintals=100,
                current_price_per_quintal=2000,
                forecast_price_per_quintal=2050,
                forecast_lower_per_quintal=1950,
                forecast_upper_per_quintal=2150,
                days_to_hold=14,
                storage_cost_per_quintal_per_day=10,
                transport_cost_now_total=3000,
                perishability=Perishability.MEDIUM,
            )
        )
        self.assertEqual(result.recommendation, Recommendation.SELL_NOW)
        self.assertLess(result.net_gain_upper, 0)
        self.assertGreater(result.break_even_forecast_price_per_quintal, 2150)

    def test_hold_when_lower_bound_clears_costs(self) -> None:
        result = evaluate_sell_hold(
            SellHoldInputs(
                quantity_quintals=100,
                current_price_per_quintal=2000,
                forecast_price_per_quintal=2600,
                forecast_lower_per_quintal=2450,
                forecast_upper_per_quintal=2750,
                days_to_hold=14,
                storage_cost_per_quintal_per_day=2,
                transport_cost_now_total=3000,
                perishability=Perishability.LOW,
            )
        )
        self.assertEqual(result.recommendation, Recommendation.HOLD_MAY_BE_BENEFICIAL)
        self.assertGreater(result.net_gain_lower, 0)
        self.assertEqual(result.storage_cost_total, 2800)

    def test_point_forecast_only_is_uncertain(self) -> None:
        result = evaluate_sell_hold(
            SellHoldInputs(
                quantity_quintals=10,
                current_price_per_quintal=1000,
                forecast_price_per_quintal=1400,
                days_to_hold=7,
            )
        )
        self.assertEqual(result.recommendation, Recommendation.UNCERTAIN)
        self.assertIsNone(result.net_gain_lower)
        self.assertTrue(result.warnings)

    def test_spoilage_override_and_remaining_quantity(self) -> None:
        result = evaluate_sell_hold(
            SellHoldInputs(
                quantity_quintals=100,
                current_price_per_quintal=1000,
                forecast_price_per_quintal=1000,
                days_to_hold=10,
                spoilage_percent_per_day=1.0,
            )
        )
        self.assertAlmostEqual(result.remaining_quantity_quintals, 100 * 0.99**10, places=4)
        self.assertEqual(result.recommendation, Recommendation.LEAN_SELL_NOW)

    def test_validation_rejects_bad_range(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_sell_hold(
                SellHoldInputs(
                    quantity_quintals=10,
                    current_price_per_quintal=1000,
                    forecast_price_per_quintal=1100,
                    forecast_lower_per_quintal=1200,
                    forecast_upper_per_quintal=1100,
                    days_to_hold=7,
                )
            )


if __name__ == "__main__":
    unittest.main()
