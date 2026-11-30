import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

from server import create_server


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.token = "test-only-token-" * 3
        with patch.dict(os.environ, {"FACTORY_TOKEN": self.token, "HOST": "127.0.0.1", "PORT": "0"}):
            self.server = create_server(Path(self.tmp.name) / "factory.db")
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=5)

    def request(self, path, body=None, authorized=True):
        headers = {"Content-Type": "application/json"}
        if authorized:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.url + path, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.load(response)

    def test_authenticated_lifecycle(self):
        self.assertEqual(self.request("/health", authorized=False), {"ok": True})
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/status", authorized=False)
        self.assertEqual(error.exception.code, 401)
        error.exception.close()
        self.request("/seed", {"tasks": [{"id": "P01", "title": "Offline test", "deps": [], "criteria": ["Tests pass"]}]})
        self.assertIsNone(self.request("/claim", {}))
        self.request("/transition", {"id": "P01", "action": "approve"})
        task = self.request("/claim", {})
        self.assertEqual(task["id"], "P01")
        self.assertIsNone(self.request("/claim", {}))
        self.request("/finish", {"id": "P01", "token": task["token"], "passed": True, "evidence": "Local HTTP smoke test"})
        self.assertEqual(self.request("/status")["tasks"][0]["status"], "review")
        self.request("/transition", {"id": "P01", "action": "accept"})
        self.assertEqual(self.request("/status")["tasks"][0]["status"], "done")

    def test_short_token_rejected(self):
        with patch.dict(os.environ, {"FACTORY_TOKEN": "short"}):
            with self.assertRaisesRegex(ValueError, "at least 32"):
                create_server(Path(self.tmp.name) / "other.db")

    def test_dashboard_is_public_but_does_not_embed_secret(self):
        with urllib.request.urlopen(self.url + "/", timeout=5) as response:
            page = response.read().decode()
            self.assertIn("text/html", response.headers["Content-Type"])
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn("SERP Factory", page)
        self.assertNotIn(self.token, page)
