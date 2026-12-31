import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_bytes()


def with_remittance(inside):
    return GOOD.replace(b"</CdtrAcct>\n      </CdtTrfTxInf>",
                        b"</CdtrAcct><RmtInf>" + inside + b"</RmtInf></CdtTrfTxInf>", 1)


def messages(data):
    return " | ".join(f["message"] for f in paylint.check(data)[0])


class RemittanceTests(unittest.TestCase):
    def test_a_second_text_line_is_refused(self):
        found = messages(with_remittance(b"<Ustrd>Invoice 1</Ustrd><Ustrd>Invoice 2</Ustrd>"))
        self.assertIn("more than one Ustrd", found)

    def test_text_and_structured_together_get_a_warning(self):
        both = b"<Ustrd>Invoice 1</Ustrd><Strd><CdtrRefInf><Ref>ABC1</Ref></CdtrRefInf></Strd>"
        findings = paylint.check(with_remittance(both))[0]
        self.assertEqual([f["level"] for f in findings], ["warning"])

    def test_one_of_them_is_fine(self):
        self.assertEqual(messages(with_remittance(b"<Ustrd>Invoice 1</Ustrd>")), "")
