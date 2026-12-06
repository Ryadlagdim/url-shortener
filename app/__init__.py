"""URL shortener: Flask + SQLite, CSRF-protected form, strict URL validation, click stats."""

import os
import re
import secrets
import sqlite3
import string
from urllib.parse import urlparse

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

ALPHABET = string.ascii_letters + string.digits
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    clicks INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def normalize_url(raw):
    """Return a clean http(s) URL or raise ValueError with a user-friendly message."""
    url = (raw or "").strip()
    if not url:
        raise ValueError("Please enter a URL.")
    if len(url) > 2048:
        raise ValueError("That URL is too long (max 2048 characters).")
    if "://" not in url:
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:(?!\d)", url):
            raise ValueError("Only http and https links are allowed.")
        url = "https://" + url
    parts = urlparse(url)
    if parts.scheme not in ("http", "https"):
        raise ValueError("Only http and https links are allowed.")
    if not parts.hostname or "." not in parts.hostname and parts.hostname != "localhost":
        raise ValueError("That does not look like a valid web address.")
    return url


def create_app(db_path=None, csrf=True):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    app.config["DATABASE"] = db_path or os.path.join(os.path.dirname(__file__), "..", "links.db")
    app.config["CSRF"] = csrf

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close(exc):
        d = g.pop("db", None)
        if d is not None:
            d.close()

    with sqlite3.connect(app.config["DATABASE"]) as conn:
        conn.executescript(SCHEMA)

    @app.before_request
    def csrf_protect():
        if app.config["CSRF"] and request.method == "POST":
            sent = request.form.get("csrf_token", "")
            if not sent or not secrets.compare_digest(sent, session.get("csrf_token", "")):
                abort(400, "Invalid or missing form token. Reload the page and try again.")

    @app.context_processor
    def inject():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return {"csrf_token": session["csrf_token"]}

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        return resp

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(500)
    def error(err):
        code = getattr(err, "code", 500)
        msg = {404: "That short link does not exist.", 500: "Something went wrong on our side."}.get(
            code, getattr(err, "description", "Bad request."))
        return render_template("error.html", code=code, message=msg), code

    def new_code():
        for _ in range(10):
            code = "".join(secrets.choice(ALPHABET) for _ in range(6))
            if not db().execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone():
                return code
        raise RuntimeError("could not allocate a code")

    @app.route("/", methods=["GET", "POST"])
    def index():
        if request.method == "POST":
            try:
                url = normalize_url(request.form.get("url"))
                alias = (request.form.get("alias") or "").strip()
                if alias and not CODE_RE.match(alias):
                    raise ValueError("Alias must be 3-32 characters: letters, digits, - or _.")
                if alias in ("stats", "static"):
                    raise ValueError("That alias is reserved.")
                code = alias or new_code()
                try:
                    db().execute("INSERT INTO links (code, url) VALUES (?, ?)", (code, url))
                    db().commit()
                except sqlite3.IntegrityError:
                    raise ValueError("That alias is already taken.")
                flash("Short link created.", "success")
                return redirect(url_for("index", created=code))
            except ValueError as exc:
                flash(str(exc), "error")
                return redirect(url_for("index"))
        rows = db().execute("SELECT * FROM links ORDER BY created_at DESC, rowid DESC LIMIT 20").fetchall()
        created = request.args.get("created")
        return render_template("index.html", links=rows, created=created, base=request.host_url)

    @app.route("/<code>")
    def follow(code):
        if not CODE_RE.match(code):
            abort(404)
        row = db().execute("SELECT url FROM links WHERE code = ?", (code,)).fetchone()
        if row is None:
            abort(404)
        db().execute("UPDATE links SET clicks = clicks + 1 WHERE code = ?", (code,))
        db().commit()
        return redirect(row["url"], code=302)

    return app
