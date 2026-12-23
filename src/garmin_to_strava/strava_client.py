"""Minimal Strava client: create an upload and check its result."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Callable, Optional

import requests

from .activity_files import ActivityFile
from .errors import AuthError, ImportStopped
from .rate_limits import RateLimiter

MAX_THROTTLED_ATTEMPTS = 3


@dataclass(frozen=True)
class UploadResult:
    status: str  # ok | duplicate | pending | error
    upload_id: Optional[str] = None
    activity_id: Optional[int] = None
    detail: Optional[str] = None


def _plain_text(message: str) -> str:
    """Strava errors may contain HTML; keep the text and the activity path."""
    message = re.sub(r"<a [^>]*href=['\"]([^'\"]*)['\"][^>]*>(.*?)</a>", r"\2 (\1)", message)
    return html.unescape(re.sub(r"<[^>]+>", "", message))


class StravaClient:
    def __init__(
        self,
        api_url: str,
        access_token: Callable[[], str],
        limiter: RateLimiter,
        timeout: float,
    ):
        self._api_url = api_url.rstrip("/")
        self._access_token = access_token
        self._limiter = limiter
        self._timeout = timeout

    def create_upload(self, activity: ActivityFile) -> UploadResult:
        return self._parse(
            self._request(
                "POST",
                "/uploads",
                files={"file": (activity.name, activity.content)},
                data={"data_type": activity.data_type, "external_id": activity.name},
            )
        )

    def get_upload(self, upload_id: str) -> UploadResult:
        return self._parse(self._request("GET", f"/uploads/{upload_id}"))

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        for _ in range(MAX_THROTTLED_ATTEMPTS):
            self._limiter.before_request(is_read=method == "GET")
            try:
                response = requests.request(
                    method,
                    self._api_url + path,
                    headers={"Authorization": f"Bearer {self._access_token()}"},
                    timeout=self._timeout,
                    **kwargs,
                )
            except requests.RequestException as error:
                raise ImportStopped(f"Could not reach Strava: {type(error).__name__}") from error
            self._limiter.record(response.headers)
            if response.status_code in (401, 403):
                raise AuthError(
                    f"Strava rejected the request (HTTP {response.status_code}). "
                    "Run './garmin-to-strava login' and check the app at strava.com/settings/api."
                )
            if response.status_code != 429:
                return response
            # Raises when the daily limit is the one exhausted.
            self._limiter.before_request(is_read=method == "GET")
            self._limiter.wait_for_next_window()
        raise ImportStopped("Strava keeps answering 429. Try again later.")

    @staticmethod
    def _parse(response: requests.Response) -> UploadResult:
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return UploadResult("error", detail=f"HTTP {response.status_code}: unexpected response")
        upload_id = body.get("id_str") or (str(body["id"]) if body.get("id") else None)
        error = body.get("error")
        if error:
            status = "duplicate" if "duplicate" in str(error).lower() else "error"
            return UploadResult(status, upload_id, detail=_plain_text(str(error)))
        if not response.ok:
            detail = body.get("status") or body.get("message") or ""
            return UploadResult("error", detail=f"HTTP {response.status_code}: {detail}")
        if body.get("activity_id"):
            return UploadResult("ok", upload_id, activity_id=body["activity_id"])
        if upload_id is None or "deleted" in str(body.get("status")).lower():
            return UploadResult("error", detail=body.get("status") or "unexpected response")
        return UploadResult("pending", upload_id)
