import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import paylint

GOOD = (Path(__file__).parent.parent / "examples" / "payments.xml").read_bytes()


def messages(data):
    return " | ".join(f["message"] for f in paylint.check(data)[0])


REPLY = (Path(__file__).parent / "status.xml").read_bytes()


def statement(amount="100.00", reference="INV-1001", direction="DBIT", iban=None, extra=""):
    iban = iban or paylint._text(paylint._load(GOOD), ".//CdtTrfTxInf/CdtrAcct/Id/IBAN")
    return (f"<Document><BkToCstmrStmt><Stmt><Ntry><Amt Ccy='EUR'>{amount}</Amt>"
            f"<CdtDbtInd>{direction}</CdtDbtInd>{extra}<BookgDt><Dt>2026-01-05</Dt></BookgDt>"
            f"<NtryDtls><TxDtls><Refs><EndToEndId>{reference}</EndToEndId></Refs>"
            f"<RltdPties><CdtrAcct><Id><IBAN>{iban}</IBAN></Id></CdtrAcct></RltdPties>"
            f"</TxDtls></NtryDtls></Ntry></Stmt></BkToCstmrStmt></Document>").encode()


class Paid(unittest.TestCase):
    def found(self, data):
        return paylint.already_paid(GOOD, paylint.read_paid(data)[0])

    def test_already_sent_payment_is_flagged(self):
        self.assertEqual(len(self.found(statement())), 1)

    def test_differences_are_not_flagged(self):
        for data in (statement(amount="100.01"), statement(reference="INV-9"),
                     statement(direction="CRDT"), statement(extra="<RvslInd>true</RvslInd>"),
                     statement(iban="NL00OTHER")):
            self.assertEqual(self.found(data), [], data)

    def test_entry_without_details_is_counted(self):
        data = (b"<Document><BkToCstmrStmt><Stmt><Ntry><CdtDbtInd>DBIT</CdtDbtInd></Ntry>"
                b"</Stmt></BkToCstmrStmt></Document>")
        self.assertEqual(paylint.read_paid(data), ([], 1))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            new, old = Path(folder) / "p.xml", Path(folder) / "s.xml"
            new.write_bytes(GOOD)
            old.write_bytes(statement())
            args = [str(new), "--paid", str(old)]
            self.assertEqual(paylint.main(args), 0)
            self.assertEqual(paylint.main(args + ["--strict"]), 1)
            self.assertEqual(paylint.main([str(new), "--paid", str(new)]), 2)


class Status(unittest.TestCase):
    def test_rejection_is_explained(self):
        findings, summary = paylint.check(REPLY)
        self.assertEqual(summary["rejected"], 1)
        self.assertEqual(findings[1]["where"], "batch SUPPLIERS, payment INV-1002")
        self.assertEqual(findings[1]["message"], "rejected: AC04 (the account is closed)")

    def test_partly_accepted_without_a_listed_rejection_fails(self):
        findings, _ = paylint.check(REPLY.replace(b"RJCT", b"ACSP"))
        self.assertEqual([f["level"] for f in findings], ["warning", "error"])

    def test_accepted_report_is_clean(self):
        data = REPLY.replace(b"PART", b"ACCP").replace(b"RJCT", b"ACSC")
        self.assertEqual(paylint.check(data)[0], [])

    def test_empty_report_is_not_a_pass(self):
        findings, _ = paylint.check(b"<Document><CstmrPmtStsRpt/></Document>")
        self.assertEqual(findings[0]["level"], "error")

    def test_bank_text_is_one_line_without_full_iban(self):
        data = REPLY.replace(b"</Rsn>", b"</Rsn><AddtlInf>bad\n::error:: DE89370400440532013000</AddtlInf>")
        message = paylint.check(data)[0][1]["message"]
        self.assertNotIn("\n", message)
        self.assertNotIn("DE89370400440532013000", message)

    def test_whole_file_rejected_with_bank_text(self):
        data = (b"<Document><CstmrPmtStsRpt><OrgnlGrpInfAndSts><GrpSts>RJCT</GrpSts>"
                b"<StsRsnInf><Rsn><Cd>DU01</Cd></Rsn><AddtlInf>Duplicate Message ID</AddtlInf>"
                b"</StsRsnInf></OrgnlGrpInfAndSts></CstmrPmtStsRpt></Document>")
        self.assertEqual(paylint.check(data)[0], [{
            "level": "error", "where": "whole file",
            "message": "rejected: DU01 (the message ID was used before); Duplicate Message ID"}])

    def test_exit_code(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = Path(folder) / "reply.xml"
            path.write_bytes(REPLY)
            self.assertEqual(paylint.main([str(path)]), 1)


class Paylint(unittest.TestCase):
    def test_example_is_clean(self):
        findings, summary = paylint.check(GOOD)
        self.assertEqual(findings, [])
        self.assertEqual(summary, {"batches": 1, "transactions": 2, "total": "350.00"})

    def test_wrong_check_digits_are_reported_without_the_full_iban(self):
        text = messages(GOOD.replace(b"DE89370400440532013000", b"DE88370400440532013000"))
        self.assertIn("wrong check digits", text)
        self.assertNotIn("DE88370400440532013000", text)

    def test_totals_must_match(self):
        self.assertIn("CtrlSum says 350.00", messages(GOOD.replace(b">100.00<", b">100.10<")))
        self.assertIn("NbOfTxs says 3", messages(GOOD.replace(b"<NbOfTxs>2", b"<NbOfTxs>3")))

    def test_bad_amounts_and_currency(self):
        self.assertIn("more than two decimals", messages(GOOD.replace(b">100.00<", b">100.001<")))
        for bad in (b"-5", b"0", b"NaN", b"1e3", b""):
            self.assertIn("not a positive number",
                          messages(GOOD.replace(b">100.00<", b">" + bad + b"<")), bad)
        self.assertIn("use EUR", messages(GOOD.replace(b'Ccy="EUR">100', b'Ccy="USD">100')))

    def test_batch_without_transactions(self):
        start, end = GOOD.index(b"<CdtTrfTxInf>"), GOOD.rindex(b"</CdtTrfTxInf>")
        empty = GOOD[:start] + GOOD[end + len(b"</CdtTrfTxInf>"):]
        self.assertIn("has no transactions", messages(empty))

    def test_repeated_reference(self):
        self.assertIn("already used", messages(GOOD.replace(b"INV-1002", b"INV-1001")))

    def test_rejects_dtd_and_other_xml(self):
        for data in (b'<!DOCTYPE x [<!ENTITY a "a">]><x/>', b"<x/>", b"not xml",
                     b'<?xml version="1.0" encoding="nope"?><x/>'):
            with self.assertRaises(ValueError):
                paylint.check(data)

    def test_missing_file_is_not_a_pass(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(paylint.main(["no-such-file.xml"]), 2)

    def test_folder_and_annotations(self):
        with tempfile.TemporaryDirectory() as folder, \
                contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(paylint.main([folder]), 2)
            (Path(folder) / "a.xml").write_bytes(GOOD.replace(b">350.00<", b">9.00<"))
            self.assertEqual(paylint.main(["--github", folder]), 1)
        self.assertIn("title=paylint::group header: CtrlSum", out.getvalue())

class MessageId(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"<MsgId>DEMO-1</MsgId>", b"")
        self.assertNotEqual(data, GOOD)
        self.assertIn("MsgId is missing", messages(data))

class Slashes(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"INV-1001", b"/INV-1001")
        self.assertNotEqual(data, GOOD)
        self.assertIn("starts or ends with /", messages(data))

class BatchId(unittest.TestCase):
    def test_rule(self):
        start, end = GOOD.index(b"<PmtInf>"), GOOD.index(b"</PmtInf>") + len(b"</PmtInf>")
        twice = GOOD[:end] + GOOD[start:end] + GOOD[end:]
        self.assertIn("used by an earlier batch", messages(twice))

class Method(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"<Dbtr>", b"<PmtMtd>DD</PmtMtd><Dbtr>")
        self.assertNotEqual(data, GOOD)
        self.assertIn("PmtMtd is", messages(data))

class Charges(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"<Dbtr>", b"<ChrgBr>DEBT</ChrgBr><Dbtr>")
        self.assertNotEqual(data, GOOD)
        self.assertIn("SEPA uses SLEV", messages(data))

class PastDate(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"<Dbtr>", b"<ReqdExctnDt>2020-01-02</ReqdExctnDt><Dbtr>")
        self.assertNotEqual(data, GOOD)
        self.assertIn("in the past", messages(data))

class Text(unittest.TestCase):
    def test_rule(self):
        data = GOOD.replace(b"</CdtrAcct></CdtTrfTxInf>" if b"</CdtrAcct></CdtTrfTxInf>" in GOOD else b"</CdtrAcct>", b"</CdtrAcct><RmtInf><Ustrd>Fee &amp; tax</Ustrd></RmtInf>")
        self.assertNotEqual(data, GOOD)
        self.assertIn("remittance text has characters", messages(data))

class MaxTotal(unittest.TestCase):
    def test_total_above_limit_fails(self):
        import contextlib, io, tempfile, paylint
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out:
            path = Path(folder) / "p.xml"
            path.write_text("<x/>")
            with mock.patch.object(paylint, "check", return_value=([], {"transactions": 1, "total": "500.00"})):
                self.assertEqual(paylint.main([str(path), "--max-total", "1000"]), 0)
                self.assertEqual(paylint.main([str(path), "--max-total", "100"]), 1)
            self.assertIn("above the limit", out.getvalue())

class BadAmount(unittest.TestCase):
    def test_usage_error_instead_of_crash(self):
        import contextlib, io, paylint
        for text in ("abc", "NaN", "Infinity"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                paylint.main(["x.xml", "--max-total", text])
            self.assertEqual(raised.exception.code, 2)


class UpperCaseExtension(unittest.TestCase):
    def test_a_folder_includes_files_ending_in_capital_xml(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.xml").write_text("x")
            Path(folder, "b.XML").write_text("x")
            self.assertEqual(len(paylint._expand([folder], ".xml")), 2)


def with_references(first, second):
    """The example with two equal payments told apart only by their structured reference."""
    def tx(number, ref):
        return (f"<CdtTrfTxInf><PmtId><EndToEndId>NOTPROVIDED</EndToEndId></PmtId>"
                f"<Amt><InstdAmt Ccy='EUR'>50.00</InstdAmt></Amt><Cdtr><Nm>Supplier</Nm></Cdtr>"
                f"<CdtrAcct><Id><IBAN>DE89370400440532013000</IBAN></Id></CdtrAcct>"
                f"<RmtInf><Strd><CdtrRefInf><Ref>{ref}</Ref></CdtrRefInf></Strd></RmtInf>"
                f"</CdtTrfTxInf>")
    return (f"<Document><CstmrCdtTrfInitn><PmtInf>{tx(1, first)}{tx(2, second)}"
            f"</PmtInf></CstmrCdtTrfInitn></Document>").encode()


class StructuredReference(unittest.TestCase):
    def test_different_invoice_references_are_not_a_double_payment(self):
        self.assertNotIn("double payment", messages(with_references("RF18539007547034",
                                                                    "RF712348231")))
        self.assertIn("double payment", messages(with_references("RF712348231", "RF712348231")))


class CreditorReference(unittest.TestCase):
    def test_rf_check_digits(self):
        good = with_references("RF18 5390 0754 7034", "RF712348231")
        self.assertNotIn("creditor reference", messages(good))
        self.assertIn("creditor reference RF19539007547034",
                      messages(with_references("RF19539007547034", "OWN-REF-7")))
        self.assertNotIn("OWN-REF-7", messages(with_references("OWN-REF-7", "RF712348231")))


class AcrossFiles(unittest.TestCase):
    def run_on(self, **files):
        with tempfile.TemporaryDirectory() as folder, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            for name, data in files.items():
                (Path(folder) / f"{name}.xml").write_bytes(data)
            status = paylint.main([folder, str(Path(folder) / f"{next(iter(files))}.xml")])
        return status, out.getvalue()

    def test_a_copied_file_is_noticed(self):
        status, out = self.run_on(a=GOOD, b=GOOD)
        self.assertEqual(status, 1)
        self.assertIn("MsgId DEMO-1 is also used by", out)
        self.assertEqual(out.count("possible double payment"), 2)

    def test_new_message_id_still_shows_the_same_payments(self):
        status, out = self.run_on(a=GOOD, b=GOOD.replace(b"DEMO-1", b"DEMO-2"))
        self.assertEqual(status, 0)
        self.assertEqual(out.count("possible double payment"), 2)

    def test_one_file_listed_twice_and_other_invoices_are_fine(self):
        other = GOOD.replace(b"DEMO-1", b"DEMO-2").replace(b"INV-100", b"INV-200")
        status, out = self.run_on(a=GOOD, b=other)
        self.assertEqual(status, 0)
        self.assertNotIn("double", out)


class KnownAccounts(unittest.TestCase):
    def run_with(self, listed):
        with tempfile.TemporaryDirectory() as folder:
            payments, accounts = Path(folder) / "p.xml", Path(folder) / "a.csv"
            payments.write_bytes(GOOD)
            accounts.write_text(listed, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                status = paylint.main([str(payments), "--known-accounts", str(accounts)])
        return status, out.getvalue()

    def test_new_and_changed_accounts(self):
        tx = paylint._load(GOOD).find(".//CdtTrfTxInf")
        iban, name = paylint._text(tx, "CdtrAcct/Id/IBAN"), paylint._text(tx, "Cdtr/Nm")
        other = "NL91ABNA0417164300"
        self.assertNotEqual(iban, other)
        status, out = self.run_with(f"iban,name\n{iban},{name}\n")
        self.assertNotIn(paylint.mask(iban), out)
        status, out = self.run_with(f"{other}\n")
        self.assertIn("is not on your list of known accounts", out)
        status, out = self.run_with(f"{other};{name.upper()}\n")
        self.assertEqual(status, 1)
        self.assertIn("with another account", out)
        self.assertNotIn(iban, out)
        self.assertEqual(self.run_with("NL00WRONG\n" + iban)[0], 2)
        self.assertEqual(self.run_with("# nothing\n")[0], 2)


if __name__ == "__main__":
    unittest.main()
