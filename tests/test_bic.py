import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_bytes()


def with_bic(bic):
    agent = f"<CdtrAgt><FinInstnId><BICFI>{bic}</BICFI></FinInstnId></CdtrAgt><Cdtr>".encode()
    return GOOD.replace(b"<Cdtr>", agent, 1)


class BicTests(unittest.TestCase):
    def test_a_bic_with_digits_in_the_bank_part_is_accepted(self):
        self.assertEqual(paylint.check(with_bic("E097DEFFXXX"))[0], [])

    def test_digits_in_the_country_part_are_still_wrong(self):
        self.assertEqual(len(paylint.check(with_bic("COBA12FF"))[0]), 1)
