"""Offline tests; no media, accounts or network required."""
import importlib
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

class TestAdaona(unittest.TestCase):
    def test_import_has_no_shell_network_or_pip(self):
        with patch("os.system") as shell, patch("socket.create_connection") as conn, patch("subprocess.run") as run:
            module = importlib.import_module("adaona")
            self.assertEqual(module.APP_VERSION, "1.1.0")
            shell.assert_not_called()
            conn.assert_not_called()
            run.assert_not_called()
    def test_flags(self):
        with TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, PYTHONUTF8="1")
            for flag, expected in [("--version", "Adaona 1.1.0"), ("--help", "interactive video / audio downloader"), ("--license", "MIT License")]:
                result = subprocess.run([sys.executable, "-m", "adaona", flag], env=env, capture_output=True, text=True, check=True, timeout=10)
                self.assertIn(expected, result.stdout)
            self.assertFalse((Path(home) / ".adaona").exists())
    def test_support_qr_disabled(self):
        import adaona
        self.assertEqual(adaona.DONATION_URL, "https://buymeacoffee.com/laitei")
        with patch.object(adaona, 'IS_TTY', True), patch.dict(os.environ, {'ADAONA_SUPPORT_QR': '0'}):
            self.assertEqual(adaona.support_qr(), [])
    def test_urls(self):
        import adaona
        self.assertEqual(adaona.extract_urls("https://example.com/a https://example.com/b"), ["https://example.com/a", "https://example.com/b"])
        self.assertEqual(adaona.extract_urls("not a link"), [])
if __name__ == "__main__":
    unittest.main()
