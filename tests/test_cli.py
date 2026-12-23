import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "ledger"

    def run_cli(self, *args, text=None):
        env = dict(os.environ, PYTHONUTF8="1")
        return subprocess.run([sys.executable, "-m", "budget_app", "-data-dir", str(self.root), *args],
                              input=text, text=True, encoding="utf-8", capture_output=True, env=env, check=False)

    def test_interactive_lifecycle(self):
        added = self.run_cli("add", text="2024-01-15\nexpense\nfood\n15000\n점심\nmeal\n")
        self.assertEqual(added.returncode, 0, added.stderr)
        identifier = added.stdout.split("id=")[1].strip()
        listing = self.run_cli("list", "-limit", "1")
        self.assertIn(identifier, listing.stdout)
        changed = self.run_cli("update", "--id", identifier, "--amount", "17000")
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertIn("17000", self.run_cli("search", "-q", "점심").stdout)
        self.assertEqual(self.run_cli("budget", "set", "-month", "2024-01", "-amount", "10000").returncode, 0)
        summary = self.run_cli("summary", "-month", "2024-01", "-top", "1")
        self.assertIn("[경고]", summary.stdout)
        self.assertEqual(self.run_cli("delete", "-id", identifier).returncode, 0)
        missing = self.run_cli("delete", "-id", identifier)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("[힌트]", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_help_and_errors(self):
        for args in (("-help",), ("search", "-help"), ("category", "add", "-help")):
            result = self.run_cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("사용 방법", result.stdout)
        for args in (("list", "-limit", "0"), ("summary", "-month", "2024-13"),
                     ("export", "-out", "x.csv"), ("unknown",)):
            result = self.run_cli(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[힌트]", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_file_error_has_exit_one_and_hint(self):
        result = self.run_cli("import", "-from", str(self.root / "missing.csv"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("[오류]", result.stderr)
        self.assertIn("[힌트]", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
