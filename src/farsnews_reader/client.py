from __future__ import annotations

import threading
import time
from urllib.parse import urljoin, urlparse

import httpx

from .errors import FarsNewsError

ORIGIN = "https://farsnews.ir"
USER_AGENT = (
    "FarsNewsReader/1.0 (+https://farsnews.ir; read-only public pages; "
    "respects robots.txt)"
)
MIN_INTERVAL_SECONDS = 1.25
DISALLOWED_PREFIXES = ("/_hybrid/",)


class RateLimiter:
    def __init__(self, min_interval: float = MIN_INTERVAL_SECONDS) -> None:
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delay = self.min_interval - (now - self._last)
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


class FarsHttp:
    """GET-only client for public farsnews.ir pages."""

    def __init__(self, timeout: float = 30.0) -> None:
        self._limiter = RateLimiter()
        self._client = httpx.Client(
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fa,en;q=0.8",
            },
            follow_redirects=True,
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def get_text(self, url: str) -> tuple[str, str]:
        """Return (final_url, text). Raises FarsNewsError."""
        self._assert_allowed(url)
        self._limiter.wait()
        try:
            response = self._client.get(url)
        except httpx.HTTPError as exc:
            raise FarsNewsError(
                "website_unavailable",
                f"Fars News could not be reached: {exc}",
                source_url=url,
                status_code=503,
            ) from exc
        if response.status_code == 404:
            raise FarsNewsError(
                "not_found",
                "The requested Fars News page was not found.",
                source_url=str(response.url),
                status_code=404,
            )
        if response.status_code == 429:
            raise FarsNewsError(
                "rate_limited",
                "Fars News rate-limited the request. Wait and retry.",
                source_url=str(response.url),
                status_code=429,
            )
        if response.status_code >= 500:
            raise FarsNewsError(
                "website_unavailable",
                f"Fars News returned HTTP {response.status_code}.",
                source_url=str(response.url),
                status_code=503,
            )
        if response.status_code >= 400:
            raise FarsNewsError(
                "website_unavailable",
                f"Fars News returned HTTP {response.status_code}.",
                source_url=str(response.url),
                status_code=response.status_code,
            )
        response.encoding = response.encoding or "utf-8"
        return str(response.url), response.text

    def _assert_allowed(self, url: str) -> None:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host not in {"farsnews.ir", "www.farsnews.ir"}:
            raise FarsNewsError(
                "invalid_input",
                "Only public https://farsnews.ir URLs are allowed.",
                source_url=url,
            )
        path = parsed.path or "/"
        for prefix in DISALLOWED_PREFIXES:
            if path.startswith(prefix):
                raise FarsNewsError(
                    "robots_disallowed",
                    "robots.txt disallows /_hybrid/; this client does not request it.",
                    source_url=url,
                    status_code=403,
                )


def abs_url(href: str, base: str = ORIGIN) -> str:
    return urljoin(base, href)
