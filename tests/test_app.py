import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import create_app, normalize_url


class NormalizeTests(unittest.TestCase):
    def test_adds_scheme(self):
        self.assertEqual(normalize_url("example.com/x"), "https://example.com/x")

    def test_rejects_bad_schemes(self):
        for bad in ("javascript:alert(1)", "ftp://example.com", "file:///etc/passwd", "data:text/html,hi"):
            with self.assertRaises(ValueError):
                normalize_url(bad)

    def test_rejects_empty_and_garbage(self):
        for bad in ("", "   ", "not a url", "http://", "a" * 3000):
            with self.assertRaises(ValueError):
                normalize_url(bad)


class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(os.path.join(self.tmp.name, "t.db"), csrf=False)
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def shorten(self, url, alias=""):
        return self.client.post("/", data={"url": url, "alias": alias}, follow_redirects=True)

    def test_create_follow_and_count(self):
        r = self.shorten("https://example.com/page")
        self.assertIn(b"Short link created", r.data)
        code = re.search(rb'href="/([A-Za-z0-9]{6})"', r.data).group(1).decode()
        resp = self.client.get("/" + code)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.headers["Location"], "https://example.com/page")
        self.client.get("/" + code)
        self.assertIn(b"<td>2</td>", self.client.get("/").data)

    def test_custom_alias_and_conflicts(self):
        self.shorten("https://example.com", "my-link")
        self.assertEqual(self.client.get("/my-link").status_code, 302)
        self.assertIn(b"already taken", self.shorten("https://other.com", "my-link").data)
        self.assertIn(b"Alias must be", self.shorten("https://other.com", "a b").data)

    def test_invalid_url_shows_message(self):
        self.assertIn(b"Only http and https", self.shorten("javascript:alert(1)").data)

    def test_unknown_code_is_404_page(self):
        r = self.client.get("/doesnotexist")
        self.assertEqual(r.status_code, 404)
        self.assertIn(b"does not exist", r.data)

    def test_html_in_url_is_escaped(self):
        self.shorten('https://example.com/?q="><script>alert(1)</script>')
        self.assertNotIn(b"<script>alert(1)", self.client.get("/").data)

    def test_security_headers(self):
        self.assertEqual(self.client.get("/").headers["X-Frame-Options"], "DENY")


class CsrfTests(unittest.TestCase):
    def test_post_requires_token(self):
        with tempfile.TemporaryDirectory() as d:
            client = create_app(os.path.join(d, "t.db")).test_client()
            self.assertEqual(client.post("/", data={"url": "https://example.com"}).status_code, 400)
            page = client.get("/").data.decode()
            token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
            r = client.post("/", data={"url": "https://example.com", "csrf_token": token}, follow_redirects=True)
            self.assertIn(b"Short link created", r.data)


if __name__ == "__main__":
    unittest.main(verbosity=1)
