import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


def messages(text):
    return " | ".join(f["message"] for f in paylint.check(text.encode())[0])


class OutsideSepa(unittest.TestCase):
    def test_it(self):
        self.assertNotIn("outside the SEPA area", messages(GOOD))
        self.assertIn("outside the SEPA area", messages(GOOD.replace("DE89370400440532013000", "TR330006100519786457841326")))


if __name__ == "__main__":
    unittest.main()
