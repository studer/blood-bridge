"""Control and MCP boundary tests. No website login or public network."""
from pathlib import Path
import json
import os
import select
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "bridge"


class Runbox(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.home = Path(tmp)
        self.env = dict(os.environ, HOME=tmp)
        self.counter = 0

    def cli(self, *args, success=True):
        result = subprocess.run([BINARY, *args], text=True, capture_output=True, env=self.env, timeout=6)
        self.assertEqual(result.returncode == 0, success, result)
        return result.stdout

    def rpc(self, proc, method, params):
        self.counter += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not method.startswith("notifications/"):
            msg["id"] = self.counter
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        if "id" in msg:
            self.assertTrue(select.select([proc.stdout], [], [], 6)[0], method)
            data = proc.stdout.readline()
            if not data:
                self.fail(proc.stderr.read())
            return json.loads(data)

    def client(self, label):
        p = subprocess.Popen([BINARY, "runbox", ROOT], cwd=self.home,
                             env=dict(self.env, BLOOD_BRIDGE_CLIENT=label), stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop, p)
        info = self.rpc(p, "initialize", dict(protocolVersion="2025-11-25", capabilities={},
                                              clientInfo=dict(name="test", version="1")))
        self.assertEqual(info["result"]["serverInfo"]["version"], "0.7.0")
        self.rpc(p, "notifications/initialized", {})
        tools = self.rpc(p, "tools/list", {})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["runbox_search", "runbox_get"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        self.assertEqual(list(tools[0]["inputSchema"]["properties"]), ["query"])
        return p

    def stop(self, p):
        if not p.stdin.closed:
            out, err = p.communicate(timeout=6)
            self.assertEqual((p.returncode, out, err), (0, "", ""))

    def test_separate_owners_and_closed_access(self):
        a = self.client("Codex")
        b = self.client("Hermes")
        rows = self.cli("sessions").splitlines()
        self.assertEqual(len(rows), 2)
        ids = {line.split()[3]: line.split()[0] for line in rows}
        self.assertNotEqual(ids["Hermes"], ids["Codex"])
        for row in rows:
            self.assertTrue(row.endswith("Signed out"))
        path = self.home / ".blood-bridge" / ("rb-" + ids["Hermes"] + ".sock")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        for client in (a, b):
            for tool, args in [("runbox_search", {"query": "hello"}), ("runbox_get", {"id": "runbox-1-0"})]:
                result = self.rpc(client, "tools/call", dict(name=tool, arguments=args))["result"]
                self.assertTrue(result["isError"])
                self.assertIn("approve", result["content"][0]["text"])
        self.cli("revoke", ids["Codex"])
        self.cli("login", "../untrusted", success=False)
        self.stop(a)
        self.assertNotIn(ids["Codex"], self.cli("sessions"))
        self.assertIn(ids["Hermes"], self.cli("sessions"))
        self.stop(b)
        self.assertEqual(self.cli("sessions"), "")

    def test_directory_permissions(self):
        directory = self.home / ".blood-bridge"
        directory.mkdir()
        directory.chmod(0o755)
        self.cli("sessions", success=False)


if __name__ == "__main__":
    unittest.main()
