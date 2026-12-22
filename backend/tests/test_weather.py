import unittest
from datetime import date

from app.services.weather import parse_daily_weather


class ParseDailyWeatherTest(unittest.TestCase):
    def test_parses_parallel_arrays(self) -> None:
        payload = {
            "daily": {
                "time": ["2026-12-01", "2026-12-02"],
                "temperature_2m_max": [23.9, 24.1],
                "temperature_2m_min": [12.9, None],
                "temperature_2m_mean": [18.4, 18.0],
                "precipitation_sum": [0.0, 4.2],
                "rain_sum": [0.0, 4.2],
            }
        }

        records = parse_daily_weather(payload)

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].date, date(2026, 12, 1))
        self.assertEqual(records[0].temperature_max_c, 23.9)
        self.assertIsNone(records[1].temperature_min_c)
        self.assertEqual(records[1].rain_mm, 4.2)


if __name__ == "__main__":
    unittest.main()
