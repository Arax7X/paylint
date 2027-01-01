import tempfile
import unittest
from pathlib import Path

import paylint


class AccountsHeader(unittest.TestCase):
    def test_header_below_a_comment(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.csv"
            path.write_text("# approved\n\nIBAN;Name\nDE89370400440532013000;First\n", encoding="utf-8")
            self.assertEqual(paylint.read_accounts(path)[0], {"DE89370400440532013000"})


if __name__ == "__main__":
    unittest.main()
