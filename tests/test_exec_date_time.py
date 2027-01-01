import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


class ExecutionDateAndTime(unittest.TestCase):
    def test_a_date_with_a_time_is_a_date(self):
        text = GOOD.replace(">2030-01-07<", "><DtTm>2030-01-07T10:00:00</DtTm><")
        self.assertEqual(paylint.check(text.encode())[0], [])


if __name__ == "__main__":
    unittest.main()
