from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .errors import FarsNewsError

CHROME_CANDIDATES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "/usr/local/bin/google-chrome",
    "/usr/bin/google-chrome",
)


def chrome_bin() -> str | None:
    for name in CHROME_CANDIDATES:
        path = shutil.which(name) if "/" not in name else (name if Path(name).exists() else None)
        if path:
            return path
    return None


def render_html(url: str, timeout: int = 35) -> str:
    """Render a JS page with headless Chrome. Used only when SSR is a shell."""
    binary = chrome_bin()
    if not binary:
        raise FarsNewsError(
            "unsupported",
            "This page needs JavaScript and no headless Chrome is available here.",
            source_url=url,
            status_code=501,
        )
    with tempfile.TemporaryDirectory(prefix="fars-chrome-", ignore_cleanup_errors=True) as tmp:
        cmd = [
            "timeout",
            "--signal=KILL",
            str(max(5, timeout - 2)),
            binary,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--user-data-dir={tmp}",
            "--window-size=1280,2200",
            f"--virtual-time-budget={min(timeout, 12) * 1000}",
            "--dump-dom",
            url,
        ]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tmp,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise FarsNewsError(
                "website_unavailable",
                "Timed out waiting for the JavaScript page to render.",
                source_url=url,
                status_code=504,
            ) from exc
        except OSError as exc:
            raise FarsNewsError(
                "unsupported",
                f"Could not start Chrome to render a JavaScript page: {exc}",
                source_url=url,
                status_code=501,
            ) from exc
    html = completed.stdout or ""
    if not html.strip() or len(html) < 500:
        raise FarsNewsError(
            "website_unavailable",
            "Chrome rendered an empty document for this Fars News page.",
            source_url=url,
            status_code=503,
        )
    return html
