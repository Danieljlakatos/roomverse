import io
import os
import unittest
from unittest import mock

from helpers import always  # noqa: F401
from roomverse import cli


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"XAI_API_KEY": ""}):
            code = cli.main(list(argv), out=buf)
        return code, buf.getvalue()

    def test_demo_runs_offline_and_is_deterministic(self):
        c1, out1 = self.run_cli("--demo", "--plain")
        c2, out2 = self.run_cli("--demo", "--plain")
        self.assertEqual(c1, 0)
        self.assertEqual(out1, out2)
        self.assertIn("WORLD #1 BEGINS", out1)
        self.assertIn("RESET", out1)
        self.assertIn("WORLD #3 BEGINS", out1)
        self.assertIn("NOTEBOOK DISCOVERED", out1)
        self.assertNotIn("\033[", out1)   # no colors when not a terminal

    def test_laws_listing_has_disclaimer(self):
        code, out = self.run_cli("--laws")
        self.assertEqual(code, 0)
        self.assertIn("illustrative", out)
        self.assertIn("Amendment IV", out)

    def test_check_key_without_key(self):
        code, out = self.run_cli("--check-key")
        self.assertEqual(code, 1)
        self.assertIn("XAI_API_KEY is not set", out)

    def test_run_brain_grok_without_key_exits_cleanly(self):
        code, out = self.run_cli("--run", "--brain", "grok", "--ticks", "1")
        self.assertEqual(code, 2)
        self.assertIn("Grok brain unavailable", out)

    def test_run_auto_falls_back_to_mock(self):
        with mock.patch.object(cli, "REAL_NOTEBOOK", os.path.join(cli.STATE_DIR, "test_run_notebook.json")):
            try:
                code, out = self.run_cli("--run", "--ticks", "3", "--reset-ticks", "2",
                                         "--tick-seconds", "0", "--seed", "1", "--fresh")
            finally:
                if os.path.exists(cli.REAL_NOTEBOOK):
                    os.remove(cli.REAL_NOTEBOOK)
        self.assertEqual(code, 0)
        self.assertIn("offline mock brain", out)
        self.assertIn("RESET", out)

    def test_bad_args(self):
        for argv in (["--reset-seconds", "0"], ["--ticks", "0"], ["--brain", "gpt"]):
            with self.assertRaises(SystemExit):
                with mock.patch("sys.stderr", io.StringIO()):
                    cli.main(argv, out=io.StringIO())


if __name__ == "__main__":
    unittest.main()
