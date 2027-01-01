"""Exercise the fixed browser fetch script against loopback, without external traffic."""
import json
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROWSER = ROOT / ".tools/blood-browser"
HTML = '<p>café</p><script>throw Error("must stay inert")</script>'.encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.paths.append(self.path)
        body = {"/limit": b"x" * 100000, "/large": b"x" * 100001,
                "/invalid": b"<p>\xff</p>"}.get(self.path, HTML)
        self.send_response({"/redirect": 302, "/missing": 404}.get(self.path, 200))
        if self.path == "/redirect":
            self.send_header("Location", "/unexpected")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Fetch(unittest.TestCase):
    def test_request_policy(self):
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.paths = []
            origin = f"http://127.0.0.1:{server.server_port}"
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                def fetch(path, *flags, limit=None):
                    script = "@fetch.js"
                    if limit is not None:
                        script = f"((bridgeLimit) => {(ROOT / 'fetch.js').read_text()})({limit})"
                    return subprocess.run(
                        [BROWSER, "eval", "--html", "<!doctype html>", "--script", script,
                         "--allow-origin", origin, "--timeout", "3000", *flags, origin + path],
                        cwd=ROOT, timeout=6, capture_output=True, check=False)

                self.assertEqual(json.loads(fetch("/").stdout), HTML.decode())
                self.assertEqual(len(json.loads(fetch("/limit").stdout)), 100000)
                self.assertEqual(len(json.loads(fetch("/large", limit=100001).stdout)), 100001)
                self.assertNotEqual(fetch("/limit", limit=99999).returncode, 0)
                for path in ["/redirect", "/missing", "/invalid", "/large"]:
                    self.assertNotEqual(fetch(path).returncode, 0, path)
                self.assertNotEqual(fetch("/blocked", "--block-private-networks").returncode, 0)
                self.assertEqual(server.paths, ["/", "/limit", "/large", "/limit", "/redirect", "/missing", "/invalid", "/large"])
            finally:
                server.shutdown()


if __name__ == "__main__":
    unittest.main()
