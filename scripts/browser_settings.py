"""Small per-user browser preference. Reading the preference never starts a server."""
import os
from pathlib import Path
import stat

MODES = ("serial", "parallel")


def preference_path():
    return Path.home() / ".config" / "lean-design-system" / "browser-mode"


def preference(path):
    """Return the selected mode and whether a broken setting needs repair."""
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return "serial", True
        with path.open("rb") as stream:
            value = stream.read(32)
        if len(value) < 32 and value.strip() in (b"serial", b"parallel"):
            return value.strip().decode("ascii"), False
    except FileNotFoundError:
        # Preserve old automation until this user saves a preference.
        return ("parallel" if os.environ.get("DESIGN_SERIAL") == "0" else "serial"), False
    except OSError:
        pass
    return "serial", True


def allow_parallel():
    return (os.cpu_count() or 1) >= 4 and preference(preference_path())[0] == "parallel"


def save(path, mode):
    import tempfile
    if mode not in MODES:
        raise ValueError("Unexpected browser mode")
    if path.is_symlink():
        raise OSError("Unexpected settings link")
    if path.is_file() and preference(path) == (mode, False):
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write((mode + "\n").encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def panel(path):
    """One short-lived loopback session. No static file or command endpoints."""
    import json
    import secrets
    import time
    from http.server import BaseHTTPRequestHandler, HTTPServer
    route = "/" + secrets.token_urlsafe(24) + "/"
    page = Path(__file__).with_name("settings.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *args):
            pass  # Do not log the session URL.

        def respond(self, content, mime="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; "
                             "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(content)

        def state(self):
            mode, broken = preference(path)
            self.server.expires = time.monotonic() + 300
            self.respond(json.dumps(dict(mode=mode, broken=broken,
                                         cpus=os.cpu_count() or 1)).encode())

        def do_GET(self):
            if self.headers.get("Host") != host:
                return self.respond(b"{}", code=403)
            if self.path == route:
                self.respond(page, "text/html")
            elif self.path == route + "mode":
                self.state()
            else:
                self.respond(b"{}", code=404)

        def do_POST(self):
            # Consume small rejected bodies too. Windows may otherwise reset
            # the socket on close before the client can read the error.
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024 or self.headers.get("Transfer-Encoding"):
                    raise ValueError()
                body = self.rfile.read(size)
                if size > 64 or len(body) != size:
                    raise ValueError()
            except ValueError:
                return self.respond(b"{}", code=400)
            if (self.path != route + "mode" or self.headers.get("Host") != host
                    or self.headers.get("Origin") != "http://" + host
                    or self.headers.get("Content-Type") != "application/json"):
                return self.respond(b"{}", code=403)
            try:
                mode = json.loads(body)
                save(path, mode)
            except ValueError:
                return self.respond(b"{}", code=400)
            except OSError:
                return self.respond(b"{}", code=500)
            self.state()

    server = HTTPServer(("127.0.0.1", 0), Handler)
    host = "127.0.0.1:" + str(server.server_port)
    server.url = "http://" + host + route
    server.timeout = 1
    server.expires = time.monotonic() + 300
    return server


def launch():
    import time
    import webbrowser
    with panel(preference_path()) as server:
        if not webbrowser.open(server.url):
            raise OSError("无法启动默认浏览器")
        while time.monotonic() < server.expires:
            server.handle_request()
