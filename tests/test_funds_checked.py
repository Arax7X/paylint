import unittest

import paylint


class FundsCheckedTests(unittest.TestCase):
    def test_accepted_after_the_funds_check_is_not_a_warning(self):
        reply = (b"<Document><CstmrPmtStsRpt><OrgnlGrpInfAndSts><GrpSts>ACFC</GrpSts>"
                 b"</OrgnlGrpInfAndSts></CstmrPmtStsRpt></Document>")
        self.assertEqual(paylint.check(reply)[0], [])
