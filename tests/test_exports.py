import unittest


class PaylintMarkdownTests(unittest.TestCase):
    def test_header_and_rows(self):
        import contextlib, io, tempfile
        from pathlib import Path
        import paylint
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.xml"
            path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">\n  <CstmrCdtTrfInitn>\n    <GrpHdr><MsgId>DEMO-1</MsgId><NbOfTxs>2</NbOfTxs><CtrlSum>350.00</CtrlSum></GrpHdr>\n    <PmtInf>\n      <PmtInfId>SUPPLIERS</PmtInfId>\n      <Dbtr><Nm>Example Trading Ltd</Nm></Dbtr>\n      <DbtrAcct><Id><IBAN>NL91ABNA0417164300</IBAN></Id></DbtrAcct>\n      <CdtTrfTxInf>\n        <PmtId><EndToEndId>INV-1001</EndToEndId></PmtId>\n        <Amt><InstdAmt Ccy="EUR">100.00</InstdAmt></Amt>\n        <Cdtr><Nm>First Supplier</Nm></Cdtr>\n        <CdtrAcct><Id><IBAN>DE89370400440532013000</IBAN></Id></CdtrAcct>\n      </CdtTrfTxInf>\n      <CdtTrfTxInf>\n        <PmtId><EndToEndId>INV-1002</EndToEndId></PmtId>\n        <Amt><InstdAmt Ccy="EUR">250.00</InstdAmt></Amt>\n        <Cdtr><Nm>Second Supplier</Nm></Cdtr>\n        <CdtrAcct><Id><IBAN>FR1420041010050500013M02606</IBAN></Id></CdtrAcct>\n      </CdtTrfTxInf>\n    </PmtInf>\n  </CstmrCdtTrfInitn>\n</Document>\n', encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                paylint.main([str(path), "--markdown", "--max-total", "1"])
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('| file |'), lines)
        self.assertGreater(len(lines), 1)


class PaylintCsvTests(unittest.TestCase):
    def test_header_and_rows(self):
        import contextlib, io, tempfile
        from pathlib import Path
        import paylint
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.xml"
            path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">\n  <CstmrCdtTrfInitn>\n    <GrpHdr><MsgId>DEMO-1</MsgId><NbOfTxs>2</NbOfTxs><CtrlSum>350.00</CtrlSum></GrpHdr>\n    <PmtInf>\n      <PmtInfId>SUPPLIERS</PmtInfId>\n      <Dbtr><Nm>Example Trading Ltd</Nm></Dbtr>\n      <DbtrAcct><Id><IBAN>NL91ABNA0417164300</IBAN></Id></DbtrAcct>\n      <CdtTrfTxInf>\n        <PmtId><EndToEndId>INV-1001</EndToEndId></PmtId>\n        <Amt><InstdAmt Ccy="EUR">100.00</InstdAmt></Amt>\n        <Cdtr><Nm>First Supplier</Nm></Cdtr>\n        <CdtrAcct><Id><IBAN>DE89370400440532013000</IBAN></Id></CdtrAcct>\n      </CdtTrfTxInf>\n      <CdtTrfTxInf>\n        <PmtId><EndToEndId>INV-1002</EndToEndId></PmtId>\n        <Amt><InstdAmt Ccy="EUR">250.00</InstdAmt></Amt>\n        <Cdtr><Nm>Second Supplier</Nm></Cdtr>\n        <CdtrAcct><Id><IBAN>FR1420041010050500013M02606</IBAN></Id></CdtrAcct>\n      </CdtTrfTxInf>\n    </PmtInf>\n  </CstmrCdtTrfInitn>\n</Document>\n', encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                paylint.main([str(path), "--csv", "--max-total", "1"])
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('file,'), lines)
        self.assertGreater(len(lines), 1)


class PaylintCsvTestsFormulas(unittest.TestCase):
    def test_formulas_are_quoted(self):
        import paylint
        self.assertEqual(paylint.safe_cell("=1+1"), "'=1+1")
        self.assertEqual(paylint.safe_cell("-12.50"), "-12.50")
        self.assertEqual(paylint.safe_cell(None), "")
