import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


class BatchIdLength(unittest.TestCase):
    def test_35_characters_at_most(self):
        for length, reported in ((35, False), (36, True)):
            text = GOOD.replace(">SUPPLIERS<", ">" + "A" * length + "<")
            messages = [f["message"] for f in paylint.check(text.encode())[0]]
            self.assertEqual("PmtInfId is longer than 35 characters" in messages, reported)


if __name__ == "__main__":
    unittest.main()
