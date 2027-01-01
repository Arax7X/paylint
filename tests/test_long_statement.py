import time
import unittest
from decimal import Decimal
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_text(encoding="utf-8")


def old(reference):
    return {"iban": "DE89370400440532013000", "amount": Decimal("100.00"), "currency": "EUR",
            "reference": reference, "text": "", "structured": "", "date": "2026-01-01"}


class LongStatement(unittest.TestCase):
    def test_a_match_is_found_quickly(self):
        head, transaction, _ = GOOD.split("<CdtTrfTxInf>")
        transaction = "<CdtTrfTxInf>" + transaction
        many = "".join(transaction.replace("INV-1001", f"NEW-{i}") for i in range(3000))
        data = (head + many + transaction + "</PmtInf></CstmrCdtTrfInitn></Document>").encode()
        paid = [old(f"OLD-{i}") for i in range(20000)] + [old("INV-1001")]
        start = time.monotonic()
        findings = paylint.already_paid(data, paid)
        self.assertLess(time.monotonic() - start, 5)
        self.assertEqual([f["where"] for f in findings], ["batch SUPPLIERS, transaction 3001"])


if __name__ == "__main__":
    unittest.main()
