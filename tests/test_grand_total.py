import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

import paylint

EXAMPLE = Path(__file__).parent.parent / "examples" / "payments.xml"


def run(paths):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        paylint.main([str(p) for p in paths])
    return out.getvalue()


class GrandTotalTest(unittest.TestCase):
    def test_several_files_end_with_their_sum(self):
        with tempfile.TemporaryDirectory() as folder:
            one, two = Path(folder) / "a.xml", Path(folder) / "b.xml"
            shutil.copy(EXAMPLE, one)
            shutil.copy(EXAMPLE, two)
            single = run([one]).splitlines()[-1]
            count = int(single.split(": ")[1].split()[0])
            total = single.split("EUR ")[1].split(",")[0]
            expected = f"all files: {count * 2} transaction(s), EUR {float(total) * 2:.2f}"
            self.assertEqual(run([one, two]).splitlines()[-1], expected)
            self.assertNotIn("all files", run([one]))


if __name__ == "__main__":
    unittest.main()
