"""Exercise the real demo server, MCP binary and Blood Browser. No personal Keychain."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))
from auth import ACCOUNTS, Keychain, Session
from mail import mailbox


class Store(Keychain):
    """Only replace the OS calls, keeping marker and serialization checks real."""
    item = b""

    def run(self, action, value=b""):
        if action == "load":
            return self.item
        if action == "delete":
            self.item = b""
        elif action == "save":
            self.item = value
        else:
            raise AssertionError(action)


class Demo(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(dir="/private/tmp")
        self.addCleanup(home.cleanup)
        self.store = Store(Path(home.name) / ".blood-bridge")
        self.now = 100
        self.auth = Session(self.store, lambda: self.now)
        directory = Path(home.name) / ".blood-bridge"
        web = self.enterContext(mailbox(directory, self.auth))
        self.assertEqual((directory / "mail.sock").stat().st_mode & 0o777, 0o600)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.shutdown)
        self.host = web.host
        self.cookie = ""
        self.proc = subprocess.Popen([ROOT / "bridge", "demo", ROOT], text=True, cwd=home.name,
                                     env=dict(os.environ, HOME=home.name), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.stop)
        self.number = 0
        hello = self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                        "clientInfo": {"name": "mail-test", "version": "1"}})
        self.assertEqual(hello["serverInfo"]["version"], "0.7.0")
        self.rpc("notifications/initialized", {}, True)
        tools = self.rpc("tools/list", {})["tools"]
        self.assertEqual([t["name"] for t in tools], ["mail_search", "mail_get"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))

    def stop(self):
        out, err = self.proc.communicate(timeout=10)
        self.assertEqual((self.proc.returncode, out, err), (0, "", ""))

    def rpc(self, method, params, notify=False):
        self.number += 1
        data = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            data["id"] = self.number
        self.proc.stdin.write(json.dumps(data) + "\n")
        self.proc.stdin.flush()
        if not notify:
            raw = self.proc.stdout.readline()
            for secret in (self.auth.cookie, self.auth.token):
                if secret:
                    self.assertNotIn(secret, raw)
            return json.loads(raw)["result"]

    def call(self, query=None, error=False, **args):
        name = "mail_get" if query is None else "mail_search"
        if query is not None:
            args["query"] = query
        result = self.rpc("tools/call", {"name": name, "arguments": args})
        self.assertEqual(result.get("isError", False), error, result)
        if not error:
            return result["structuredContent"]

    def request(self, path, status=200, form=None, **headers):
        conn = http.client.HTTPConnection(self.host, timeout=4)
        try:
            common = {"Cookie": self.cookie, "Origin": "http://" + self.host,
                      "Content-Type": "application/x-www-form-urlencoded"}
            conn.request("GET" if form is None else "POST", path, None if form is None else urlencode(form),
                         {**common, **headers})
            response = conn.getresponse()
            if response.getheader("Set-Cookie"):
                self.cookie = response.getheader("Set-Cookie").split(";")[0]
            body = response.read().decode()
            self.assertEqual(response.status, status, body[:100])
            return body
        finally:
            conn.close()

    def login(self, account="alice@example.test"):
        self.request("/login", form={"account": account, "password": ACCOUNTS[account]})
        self.request("/verify", 303, {"code": self.auth.pending["code"]})

    def test_read_revoke_switch_expire(self):
        self.call("Lantern", error=True)
        self.login()
        self.assertIn("Lantern", self.request("/"))
        self.call("Lantern", error=True)
        self.request("/connect", 303, {})
        token = self.auth.token
        results = self.call("Lantern")["items"]
        self.assertEqual(len(results), 2)
        first = results[0]["id"]
        self.assertIn("Studio 4", self.call(id=first)["body"])
        self.assertEqual(self.call("Harbour")["items"], [])
        self.call(id=first, error=True)
        stale = self.call("train", fresh=True)["items"][0]["id"]
        self.request("/revoke", 303, {})
        self.request("/inbox", 401, **{"X-Bridge-Grant": token})
        self.call(id=stale, error=True)
        self.request("/connect", 303, {})
        stale = self.call("Lantern")["items"][0]["id"]
        self.request("/logout", 303, {})
        self.login("bob@example.test")
        self.request("/connect", 303, {})
        self.call(id=stale, error=True)
        self.assertEqual(self.call("Lantern")["items"], [])
        hit = self.call("Harbour")["items"][0]["id"]
        self.assertIn("Pier 7", self.call(id=hit)["body"])
        self.now += 1800
        self.call(id=hit, error=True)
        self.request("/inbox", 401)
        self.login()
        self.request("/connect", 303, {})
        self.assertTrue(self.call("train")["items"])
        self.request("/logout", 303, {})
        self.call("train", error=True)

    def test_login_boundary(self):
        self.request("/login", 403, {}, Origin="https://example.test")
        self.request("/", 403, Host="example.test")
        self.request("/connect", 401, {})
        self.request("/login", 401, {"account": "alice@example.test", "password": "wrong"})
        credentials = {"account": "alice@example.test", "password": "lantern"}
        self.request("/login", form=credentials)
        code = self.auth.pending["code"]
        for _ in range(3):
            self.request("/verify", 401, {"code": "invalid"})
        self.request("/verify", 401, {"code": code})
        self.request("/login", form=credentials)
        self.now += 91
        self.request("/verify", 401, {"code": self.auth.pending["code"]})
        self.call("train", error=True, password="fake")
        self.login()
        self.request("/connect", 303, {})
        self.request("/logout", 403, {}, **{"X-Bridge-Grant": self.auth.token})
        self.assertIsNone(self.store.load())
        self.assertEqual(self.call('q&x="</script>é')["items"], [])

    def test_remember_resume_and_forget(self):
        self.login()
        self.request("/connect", 303, {"remember": "on"})
        old = self.auth.token
        other = Session(self.store, lambda: self.now)
        self.assertIsNone(other.token)
        key = other.challenge(None, None, True)
        self.assertTrue(other.verify(key, other.pending["code"]))
        self.assertNotEqual(old, other.token)
        self.assertEqual(self.auth.until, other.until)
        other.revoke()
        self.assertIsNone(self.store.load())
        other.connect(True)
        other.logout()
        self.assertIsNone(self.store.load())
        self.auth.connect(True)
        self.now += 1800
        self.assertIsNone(Session(self.store, lambda: self.now).saved)
        self.assertIsNone(self.store.load())


if __name__ == "__main__":
    unittest.main()
