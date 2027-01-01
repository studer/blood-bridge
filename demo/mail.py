"""Run the synthetic mailbox on loopback. No credentials are accepted over MCP."""
import fcntl
import json
import os
import sys
from contextlib import contextmanager
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import BaseRequestHandler, UnixStreamServer
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit

from auth import Keychain, Session
import ui


class Grants(BaseRequestHandler):
    def handle(self):
        with self.server.lock:
            session = self.server.session
            session.expire()
            if session.token:
                self.request.sendall(json.dumps(dict(port=self.server.port, token=session.token)).encode())


class Mail(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def reply(self, content="", status=200, cookie=None, notice=""):
        data = ui.page(content, notice).encode() if content else b""
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie", f"bb_mail={cookie}; HttpOnly; SameSite=Strict; Path=/" + ("" if cookie else "; Max-Age=0"))
        if status == 303:
            self.send_header("Location", "/")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.dispatch(None)

    def do_POST(self):
        if (self.headers.get("Origin") != "http://" + self.server.host or
                self.headers.get_content_type() != "application/x-www-form-urlencoded" or
                "X-Bridge-Grant" in self.headers):
            return self.reply(status=403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 1024:
                return self.reply(status=413)
            values = parse_qs(self.rfile.read(size).decode(), max_num_fields=4)
        except ValueError:
            return self.reply(status=400)
        self.dispatch({k: v[0] for k, v in values.items()})

    def dispatch(self, form):
        if self.headers.get("Host") != self.server.host:
            return self.reply(status=403)
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            cookie = cookies["bb_mail"].value if "bb_mail" in cookies else ""
            with self.server.lock:
                session = self.server.session
                session.expire()
                self.route(session, cookie, form)
        except (CookieError, ValueError):
            self.reply(status=400)
        except RuntimeError:
            self.reply('<a href="/">Return to Mail</a>', 503, notice="Keychain unavailable. Check the saved demo item before resuming.")

    def route(self, session, cookie, form):
        signed_in = bool(cookie and session.cookie == cookie)
        if form is None:
            target = urlsplit(self.path)
            grant = self.headers.get("X-Bridge-Grant")
            if grant is not None:
                if not session.approved(grant):
                    return self.reply(status=401)
            elif not signed_in:
                return self.reply(ui.login(session), 200 if target.path == "/" else 401)
            query = parse_qs(target.query, max_num_fields=1).get("q", [""])[0]
            content = ui.mailbox(session.account, "/inbox" if target.path == "/" else target.path, query)
            if content is None:
                return self.reply(status=404)
            return self.reply(content if grant is not None else ui.controls(session) + content)

        if self.path in ("/login", "/resume"):
            if signed_in:
                return self.reply(status=303)
            key = session.challenge(form.get("account"), form.get("password"), self.path == "/resume")
            if not key:
                return self.reply(ui.login(session), 401, notice="Check the demo credentials and try again.")
            return self.reply(ui.verify(), cookie=key)
        if self.path == "/verify":
            if session.verify(cookie, form.get("code")):
                return self.reply(status=303, cookie=session.cookie)
            return self.reply(ui.verify() if session.pending else ui.login(session), 401,
                              notice="Code invalid or expired. Start over if needed.")
        if not signed_in:
            return self.reply(status=401)
        if self.path == "/connect":
            session.connect(form.get("remember") == "on")
        elif self.path == "/revoke":
            session.revoke()
        elif self.path == "/logout":
            session.logout()
            return self.reply(status=303, cookie="")
        else:
            return self.reply(status=404)
        self.reply(status=303)


@contextmanager
def mailbox(directory, session=None):
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if directory.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("The demo needs its own private directory")
    path = directory / "mail.sock"
    with (directory / "lock").open("a") as lock, ThreadingHTTPServer(("127.0.0.1", 0), Mail) as web:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.is_socket():
            path.unlink()
        web.host = f"127.0.0.1:{web.server_port}"
        web.session = session or Session(Keychain(directory))
        web.lock = Lock()
        with UnixStreamServer(str(path), Grants) as grants:
            path.chmod(0o600)
            grants.session, grants.lock, grants.port = web.session, web.lock, web.server_port
            thread = Thread(target=grants.serve_forever, daemon=True)
            thread.start()
            try:
                yield web
            finally:
                grants.shutdown()
                thread.join()
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        with mailbox(Path.home() / ".blood-bridge") as server:
            print(f"Open http://{server.host}/ in your browser. Leave this terminal open for demo codes.", flush=True)
            if sys.argv[1:] == ["--open"]:
                import webbrowser
                webbrowser.open(f"http://{server.host}/")
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except BlockingIOError:
        raise SystemExit("Another demo mailbox is already running.")
