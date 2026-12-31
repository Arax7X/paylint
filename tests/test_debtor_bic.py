import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


def messages(text):
    return " | ".join(f["message"] for f in paylint.check(text.encode())[0])


class DebtorBic(unittest.TestCase):
    def test_it(self):
        bank = "<DbtrAgt><FinInstnId><BIC>{}</BIC></FinInstnId></DbtrAgt><CdtTrfTxInf>"
        self.assertIn("debtor BIC", messages(GOOD.replace("<CdtTrfTxInf>", bank.format("NOPE"), 1)))
        self.assertNotIn("debtor BIC", messages(GOOD.replace("<CdtTrfTxInf>", bank.format("INGBNL2A"), 1)))


if __name__ == "__main__":
    unittest.main()
