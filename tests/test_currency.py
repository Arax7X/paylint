import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_bytes()


class CurrencyTests(unittest.TestCase):
    def test_a_wrong_currency_is_reported_even_when_the_amount_is_bad_too(self):
        start = GOOD.index(b"<InstdAmt")
        end = GOOD.index(b"</InstdAmt>", start)
        data = GOOD[:start] + b'<InstdAmt Ccy="USD">0.00' + GOOD[end:]
        found = " | ".join(f["message"] for f in paylint.check(data)[0])
        self.assertIn("currency is 'USD'", found)
        self.assertIn("not a positive number", found)
