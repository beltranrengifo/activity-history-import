# Contributing

Issues and pull requests are welcome.

## Set up

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e '.[dev]'
```

## Before opening a pull request

```bash
.venv/bin/ruff check .
.venv/bin/ruff format .
.venv/bin/pytest --cov
```

- The tests use synthetic files, an in-memory keychain and a local fake of the Strava API. They need no account, credentials or connection.
- Never commit real activity files: they contain your location and health data.
- Never paste tokens, your Client Secret or activity files in an issue.
- Keep the English and Spanish READMEs in sync.

## Release

1. Update `__version__` in `src/activity_history_import/__init__.py` and `CHANGELOG.md`.
2. Once CI passes on `main`, create the release: `gh release create vX.Y.Z`.
