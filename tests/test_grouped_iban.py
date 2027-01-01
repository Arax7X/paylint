import unittest

import paylint


class GroupedIban(unittest.TestCase):
    def test_grouped_ibans_are_shortened(self):
        self.assertEqual(paylint._clean("Account DE89 3704 0044 0532 0130 00 CLOSED"),
                         "Account DE89\u20263000 CLOSED")
        self.assertEqual(paylint._clean("see NL91-ABNA-0417-1643-00."), "see NL91\u20264300.")
        self.assertEqual(paylint._clean("NL91ABNA0417164300"), "NL91\u20264300")

    def test_other_text_stays(self):
        for text in ("REF12 INVOICE 2026", "batch AB12 CD"):
            self.assertEqual(paylint._clean(text), text)


if __name__ == "__main__":
    unittest.main()
