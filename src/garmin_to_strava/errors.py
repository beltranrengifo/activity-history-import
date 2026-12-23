class ImportStopped(Exception):
    """The run cannot continue; progress is already saved."""


class DailyLimitReached(ImportStopped):
    """Strava's daily request limit is exhausted."""


class AuthError(ImportStopped):
    """Strava authorization is missing or was rejected."""
