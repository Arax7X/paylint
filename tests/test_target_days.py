import unittest
from datetime import date

import paylint


class TargetDayTests(unittest.TestCase):
    def test_weekends_and_the_six_holidays_are_closed(self):
        closed = ["2027-01-01", "2027-03-26", "2027-03-29", "2027-05-01", "2026-12-25", "2027-12-26",
                  "2027-01-02", "2028-04-14", "2028-04-17"]
        for day in closed:
            self.assertTrue(paylint.target_closed(date.fromisoformat(day)), day)

    def test_ordinary_days_are_open(self):
        for day in ["2027-01-04", "2027-03-25", "2027-03-30", "2027-05-03", "2026-12-31"]:
            self.assertFalse(paylint.target_closed(date.fromisoformat(day)), day)
