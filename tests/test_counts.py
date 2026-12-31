import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_bytes()


class CountTests(unittest.TestCase):
    def test_a_count_with_leading_zeros_is_the_same_number(self):
        data = GOOD.replace(b"<NbOfTxs>2</NbOfTxs>", b"<NbOfTxs>002</NbOfTxs>")
        self.assertEqual(paylint.check(data)[0], [])

    def test_a_wrong_count_is_still_reported(self):
        data = GOOD.replace(b"<NbOfTxs>2</NbOfTxs>", b"<NbOfTxs>003</NbOfTxs>")
        self.assertEqual(len(paylint.check(data)[0]), 1)
