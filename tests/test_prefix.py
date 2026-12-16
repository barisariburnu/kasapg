import asyncio
import unittest
from pathlib import Path

from fastapi import Request, Response

from kasapg import app


def request(prefix=""):
    headers = [(b"x-forwarded-prefix", prefix.encode())] if prefix else []
    return Request({"type": "http", "method": "POST", "path": "/login", "scheme": "http",
                    "server": ("localhost", 80), "headers": headers, "query_string": b""})


class ProxyPath(unittest.TestCase):
    def test_cookie_scope_and_removal(self):
        self.addCleanup(app.sessions.clear)
        for prefix, path in (("", "/"), ("/kasapg", "/kasapg/")):
            req = request(prefix)
            response = Response()
            app.start_session(req, response)
            header = response.headers["set-cookie"]
            self.assertTrue(header.startswith("kasapg_session="))
            self.assertIn("Path=" + path + ";", header)
            self.assertIn("HttpOnly", header)
            self.assertEqual("Secure" in header, bool(prefix))
            req.scope["headers"].append((b"cookie", header.split(";")[0].encode()))
            self.assertTrue(app.session(req)["active"])
            app.auth(req)
            expired = Response()
            app.logout(req, expired)
            self.assertIn("Path=" + path + ";", expired.headers["set-cookie"])
            self.assertFalse(app.session(req)["active"])

    def test_dialog_style_nonce_is_unique_and_scoped(self):
        async def render(req):
            return app.index(req)

        seen = set()
        for _ in range(2):
            req = request("/kasapg")
            req.scope.update(method="GET", path="/")
            response = asyncio.run(app.protect(req, render))
            nonce = req.state.style_nonce
            self.assertNotIn(nonce, seen)
            seen.add(nonce)
            self.assertIn(f'nonce="{nonce}"', response.body.decode())
            policy = response.headers["Content-Security-Policy"]
            self.assertIn(f"style-src 'self' 'nonce-{nonce}'", policy)
            self.assertNotIn("unsafe-inline", policy)
            self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_no_root_static_links(self):
        html = (Path(app.static) / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r'(?:src|href)="/')
