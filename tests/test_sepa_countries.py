import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


def messages(text):
    return " | ".join(f["message"] for f in paylint.check(text.encode())[0])


class NewSepaCountries(unittest.TestCase):
    def test_it(self):
        for iban in ("AL47212110090000000235698741", "MD24AG000225100013104168", "MK07250120000058984", "RS35260005601001611379", "ME25505000012345678951"):
            self.assertIsNone(paylint.iban_problem(iban), iban)
            self.assertIn("characters", paylint.iban_problem(iban[:-1]), iban)


if __name__ == "__main__":
    unittest.main()
