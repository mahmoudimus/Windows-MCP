"""Durable indicator failures must be useful without retaining private data."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from windows_mcp.desktop.indicator_diagnostics import _MAX_BYTES, record_failure


class IndicatorDiagnosticsTests(unittest.TestCase):
    def test_exception_receipt_redacts_message_paths_and_locals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "indicator.jsonl"
            secret = "secret-token-and-private-window-title"

            def fail():
                raise RuntimeError(secret)

            try:
                fail()
            except RuntimeError as exc:
                with patch.dict(os.environ, {"WINDOWS_MCP_INDICATOR_DIAGNOSTICS": str(path)}):
                    record_failure(
                        "rebuild_layers",
                        error=exc,
                        heartbeat=0.01,
                        version=7,
                        applied=6,
                        thread_alive=True,
                    )
            raw = path.read_text()
            receipt = json.loads(raw)
            self.assertNotIn(secret, raw)
            self.assertNotIn(str(path), raw)
            self.assertNotIn(__file__, raw)
            self.assertEqual(receipt["operation"], "rebuild_layers")
            self.assertEqual(receipt["errorType"], "RuntimeError")
            self.assertIn("fail", receipt["frames"])
            self.assertEqual((receipt["version"], receipt["applied"]), (7, 6))
            self.assertTrue(receipt["threadAlive"])
            self.assertGreaterEqual(receipt["heartbeatAgeMs"], 0)

    def test_rotates_one_bounded_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "indicator.jsonl"
            path.write_bytes(b"x" * _MAX_BYTES)
            with patch.dict(os.environ, {"WINDOWS_MCP_INDICATOR_DIAGNOSTICS": str(path)}):
                record_failure("activate_timeout", version=3, applied=2)
            self.assertEqual(path.with_name(path.name + ".previous").stat().st_size, _MAX_BYTES)
            self.assertEqual(json.loads(path.read_text())["operation"], "activate_timeout")

    def test_relative_target_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = Path.cwd()
            try:
                os.chdir(directory)
                with patch.dict(
                    os.environ, {"WINDOWS_MCP_INDICATOR_DIAGNOSTICS": "indicator.jsonl"}
                ):
                    record_failure("activate_timeout")
            finally:
                os.chdir(previous)
            self.assertFalse((Path(directory) / "indicator.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
