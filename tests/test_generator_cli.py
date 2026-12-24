import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from data.generator import main

class GeneratorCLITests(unittest.TestCase):
    def test_seeded_csvs_repeat_and_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            a,b=Path(root)/"a",Path(root)/"b"
            args=["--customers","3","--transactions","1","--start-date","2026-01-01","--customer-seed","9","--transaction-seed","10"]
            with contextlib.redirect_stdout(io.StringIO()):
                main(args+["--output-dir",str(a)])
                main(args+["--output-dir",str(b)])
            for name in ("customers.csv","transactions.csv"):
                self.assertEqual((a/name).read_bytes(),(b/name).read_bytes())
            original=(a/"customers.csv").read_bytes()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args+["--output-dir",str(a)])
            self.assertEqual((a/"customers.csv").read_bytes(),original)
    def test_known_conflict_prevents_creating_other_file(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"transactions.csv"
            p.write_text("original")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--customers","1","--transactions","1","--output-dir",root])
            self.assertFalse((Path(root)/"customers.csv").exists())
            self.assertEqual(p.read_text(),"original")
