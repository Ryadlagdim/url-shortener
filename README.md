# URL Shortener

A small link shortener. Paste a URL, get a short link, see how many times it was used. Built with security in mind: CSRF tokens, only http(s) targets, parameterised SQL, escaped output and security headers.

## Screenshots

![Short links with click counts](screenshots/app.png)

Responsive from 375px phones to wide desktops:

<img src="screenshots/mobile.png" alt="Mobile view" width="260">

_Screenshots are real captures of the running project._

## Features

- Random 6 character codes or your own alias
- Click counter per link
- Only `http` and `https` targets (blocks `javascript:`, `data:`, `file:` and others)
- CSRF-protected form, security headers, friendly 400/404/500 pages
- SQLite with parameterised queries

## Requirements

Python 3.9+

## Run

```bash
pip install -r requirements.txt
python run.py
```

Then open http://127.0.0.1:5000. The database file `links.db` is created automatically. Set the `SECRET_KEY` environment variable in production.

## Tests

```bash
python tests/test_app.py
```

10 tests: URL validation, redirects and click counts, aliases and conflicts, XSS escaping, headers, CSRF.

## Project structure

```
app/__init__.py   # app factory, validation, routes
app/templates/
run.py
tests/test_app.py
```

## License

MIT
