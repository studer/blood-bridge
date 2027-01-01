"""Single-user, synthetic sessions. Only an approved read grant leaves this app."""
import json
from pathlib import Path
import secrets
import subprocess
import time

ACCOUNTS = {"alice@example.test": "lantern", "bob@example.test": "harbour"}
LIFETIME = 1800


class Keychain:
    def __init__(self, directory):
        self.marker = directory / "remembered"
        self.helper = Path(__file__).resolve().parents[1] / ".tools/mail-keychain"

    def run(self, action, value=b""):
        try:
            return subprocess.run([self.helper, action], input=value, capture_output=True,
                                  timeout=15, check=True).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("Keychain unavailable") from exc

    def save(self, account, until):
        self.run("save", json.dumps([account, until]).encode())
        self.marker.touch(mode=0o600)

    def load(self):
        if not self.marker.exists():
            return None
        value = json.loads(self.run("load") or b"null")
        if (isinstance(value, list) and len(value) == 2 and value[0] in ACCOUNTS
                and type(value[1]) is int and value[1] <= time.time() + LIFETIME):
            return value
        self.forget()
        return None

    def forget(self):
        if self.marker.exists():
            # Disable restore even when the OS refuses to delete the item.
            self.marker.unlink()
            self.run("delete")


class Session:
    def __init__(self, store, clock=time.time):
        self.store, self.clock = store, clock
        self.pending = self.cookie = self.token = self.account = None
        self.until = 0
        self.saved = store.load()
        self.expire()

    def expire(self):
        now = self.clock()
        if self.pending and now >= self.pending["end"]:
            self.pending = None
        if (self.account and now >= self.until) or (self.saved and now >= self.saved[1]):
            self.logout()

    def revoke(self):
        self.token = self.saved = None
        self.store.forget()

    def logout(self):
        self.account = self.pending = self.cookie = None
        self.revoke()

    def challenge(self, account, password, resume=False):
        self.expire()
        if resume:
            if not self.saved:
                return None
            account = self.saved[0]
        elif account not in ACCOUNTS or ACCOUNTS[account] != password:
            return None
        key = secrets.token_hex(24)
        self.pending = dict(account=account, key=key, code=f"{secrets.randbelow(1000000):06d}",
                            end=self.clock() + 90, tries=3, resume=resume)
        print(f"Demo code for {account}  ·  {self.pending['code']}  ·  valid for 90 seconds", flush=True)
        return key

    def verify(self, key, code):
        self.expire()
        p = self.pending
        if not p or key != p["key"]:
            return False
        p["tries"] -= 1
        if code != p["code"]:
            if not p["tries"]:
                self.pending = None
            return False
        self.pending = None
        if p["resume"]:
            if not self.saved or self.saved[0] != p["account"]:
                return False
            self.until = self.saved[1]
            self.token = secrets.token_hex(32)
        else:
            self.logout()
            self.until = int(self.clock()) + LIFETIME
        self.account = p["account"]
        self.cookie = secrets.token_hex(32)
        return True

    def connect(self, remember):
        self.expire()
        if not self.account:
            return
        self.revoke()
        if remember:
            self.store.save(self.account, self.until)
            self.saved = [self.account, self.until]
        self.token = secrets.token_hex(32)

    def approved(self, value):
        self.expire()
        return bool(self.token and secrets.compare_digest(self.token.encode(), value.encode()))
