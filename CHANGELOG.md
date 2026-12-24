# Changelog

This project follows [Semantic Versioning](https://semver.org).

## 1.0.0 - 2026-12-24

First public release.

- Import a full Garmin data export into Strava: FIT, GPX and TCX files, also inside nested zips.
- `setup`: guided setup from the Garmin export to the first upload.
- `scan`: offline summary of the export, by year.
- Resumable uploads that respect Strava's 15-minute and daily limits.
- Skips files that are not activities and Garmin Explore map data.
- Optional `--before` and `--limit` filters.
- Credentials from the system keychain, environment variables, LastPass or any password manager.
- Optional Claude Code skill that works only with the local export.
