import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


class IdentifierCharacters(unittest.TestCase):
    def test_a_warning_for_each_kind_of_id(self):
        for old, new in (("DEMO-1", "DEMO_1"), ("SUPPLIERS", "L\u00d6HNE"), ("INV-1001", "INV#1001")):
            findings = paylint.check(GOOD.replace(f">{old}<", f">{new}<").encode())[0]
            self.assertEqual([f["level"] for f in findings], ["warning"], new)
            self.assertIn("characters outside the basic SEPA set", findings[0]["message"])


if __name__ == "__main__":
    unittest.main()
