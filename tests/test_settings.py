"""Run settings requests in a temporary profile without opening the user's browser."""
from http.client import HTTPConnection
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("browser_settings", ROOT / "scripts/browser_settings.py")
settings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(settings)


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test" / "browser-mode"

    def test_default_legacy_and_saved_precedence(self):
        with patch.object(settings, "preference_path", return_value=self.path), patch.dict(os.environ):
            os.environ.pop("DESIGN_SERIAL", None)
            self.assertFalse(settings.allow_parallel())
            self.assertFalse(self.path.parent.exists())
            os.environ["DESIGN_SERIAL"] = "0"
            with patch.object(os, "cpu_count", return_value=8):
                self.assertTrue(settings.allow_parallel())
                settings.save(self.path, "serial")
                self.assertFalse(settings.allow_parallel())
                settings.save(self.path, "parallel")
                self.assertTrue(settings.allow_parallel())
                self.path.write_bytes(b"parallel" + b" " * 512)
                self.assertFalse(settings.allow_parallel())
                self.assertEqual(settings.preference(self.path), ("serial", True))
            settings.save(self.path, "parallel")
            with patch.object(os, "cpu_count", return_value=2):
                self.assertFalse(settings.allow_parallel())

    def test_no_rewrite_or_partial_save(self):
        settings.save(self.path, "serial")
        with patch.object(os, "replace", side_effect=PermissionError):
            settings.save(self.path, "serial")
            with self.assertRaises(PermissionError):
                settings.save(self.path, "parallel")
        self.assertEqual(self.path.read_bytes(), b"serial\n")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_panel_limits_requests_and_persists(self):
        with settings.panel(self.path) as server:
            thread = threading.Thread(target=server.serve_forever, args=(.03,), daemon=True)
            thread.start()
            url = urlsplit(server.url)
            def post(payload, route=url.path, **extra):
                headers = {"Origin":"http://" + url.netloc, "Content-Type":"application/json", **extra}
                conn = HTTPConnection(url.netloc, timeout=5)
                try:
                    conn.request("POST", route + "mode", json.dumps(payload), headers)
                    response = conn.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    conn.close()
            try:
                self.assertEqual(post("parallel", "/")[0], 403)
                self.assertEqual(post("parallel", Origin="null")[0], 403)
                self.assertEqual(post("parallel", Host="other.invalid")[0], 403)
                for payload in (None, "random", {}, ["serial"], "x"*100):
                    self.assertEqual(post(payload)[0], 400)
                self.assertFalse(self.path.exists())
                self.assertEqual(post("parallel")[1]["mode"], "parallel")
                self.assertEqual(settings.preference(self.path), ("parallel", False))
            finally:
                server.shutdown()
                thread.join(5)


if __name__ == "__main__":
    unittest.main()
