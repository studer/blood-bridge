"""Optional local test. The user handles sign-in. Never print mail or credentials."""
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

BASE = Path(__file__).resolve().parents[1]
BRIDGE = BASE / "bridge"


def cli(*args):
    return subprocess.run([BRIDGE, *args], timeout=10, capture_output=True, text=True).stdout


def run(process, label):
    seq = 0

    def rpc(method, params):
        nonlocal seq
        seq += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not method.startswith("notifications/"):
            msg["id"] = seq
        process.stdin.write(json.dumps(msg) + "\n")
        process.stdin.flush()
        if "id" in msg:
            return json.loads(process.stdout.readline()).get("result", {})

    def call(name, args):
        return rpc("tools/call", {"name": name, "arguments": args})

    rpc("initialize", dict(protocolVersion="2025-11-25", capabilities={},
                           clientInfo=dict(name=label, version="1")))
    rpc("notifications/initialized", {})
    rows = [row for row in cli("sessions").splitlines() if label in row]
    if len(rows) != 1:
        raise SystemExit("Unable to identify the local client.")
    session = rows[0].split()[0]
    if "Signing in" not in cli("login", session):
        raise SystemExit("Cannot launch viewer.")
    print("Sign in locally. Approval will search for Runbox and read the first match.", flush=True)
    while process.poll() is None:
        time.sleep(1)
        status = next((r for r in cli("sessions").splitlines() if r.startswith(session)), None)
        if status is None:
            continue
        if status.endswith("Connected"):
            break
        if not status.endswith("Signing in"):
            raise SystemExit("Login cancelled or unsupported. Access closed.")
    found = call("runbox_search", {"query": "Runbox"})
    if found.get("isError"):
        error = found.get("content", [{}])[0].get("text", "")
        if "unexpected search layout" in error:
            raise SystemExit("Sign-in and consent passed. Search failed at message layout validation.")
        if "access is closed" in error:
            raise SystemExit("Consent passed. Search failed because the browser session closed.")
        raise SystemExit("Search failed. Check session status and the Runbox layout.")
    rows = found["structuredContent"]["items"]
    if not rows:
        raise SystemExit("Search worked but the inbox page contained no matching subject or sender.")
    lookup = {"id": rows[0]["id"]}
    if not call("runbox_get", lookup).get("structuredContent", {}).get("body"):
        raise SystemExit("Search passed. Message read failed.")
    if "Signed out" not in cli("revoke", session) or not call("runbox_get", lookup).get("isError"):
        raise SystemExit("Revocation check failed.")
    print("Passed sign-in, consent, search, read and revocation.")


if __name__ == "__main__":
    label = "Local-test-" + uuid.uuid4().hex[:8]
    with subprocess.Popen([BRIDGE, "runbox", BASE], env=dict(os.environ, BLOOD_BRIDGE_CLIENT=label),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            run(proc, label)
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.terminate()
