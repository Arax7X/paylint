import unittest
from decimal import Decimal

import paylint


def file(*amounts):
    rows = "".join(f'<CdtTrfTxInf><Amt><InstdAmt Ccy="EUR">{a}</InstdAmt></Amt><Cdtr><Nm>Acme</Nm></Cdtr></CdtTrfTxInf>'
                   for a in amounts)
    return f"<Document><CstmrCdtTrfInitn><PmtInf>{rows}</PmtInf></CstmrCdtTrfInitn></Document>".encode()


class MaxAmountTest(unittest.TestCase):
    def test_only_payments_above_the_limit(self):
        found = paylint.large_payments(file("100", "100.01", "abc"), Decimal(100))
        self.assertEqual([f["where"] for f in found], ["batch 1, transaction 2"])
        self.assertIn("100.01 to Acme", found[0]["message"])

if __name__ == "__main__":
    unittest.main()
