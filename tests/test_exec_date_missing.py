import re
import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


def messages(text):
    return " | ".join(f["message"] for f in paylint.check(text.encode())[0])


class MissingExecutionDate(unittest.TestCase):
    def test_it(self):
        self.assertNotIn("ReqdExctnDt is missing", messages(GOOD))
        without = re.sub(r"\s*<ReqdExctnDt>.*?</ReqdExctnDt>", "", GOOD, flags=re.S)
        self.assertIn("ReqdExctnDt is missing", messages(without))


if __name__ == "__main__":
    unittest.main()
