from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .errors import FarsNewsError


def _candidate_paths() -> list[Path]:
    """Return common Chrome/Chromium/Edge installation paths on each OS."""
    paths = [
        Path("/usr/local/bin/google-chrome"),
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/chromium"),
        Path("/usr/bin/chromium-browser"),
    ]

    # Windows commonly installs browsers outside PATH.
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432"):
        root = os.environ.get(variable)
        if root:
            base = Path(root)
            paths.extend(
                [
                    base / "Google/Chrome/Application/chrome.exe",
                    base / "Microsoft/Edge/Application/msedge.exe",
                ]
            )

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data)
        paths.extend(
            [
                base / "Google/Chrome/Application/chrome.exe",
                base / "Microsoft/Edge/Application/msedge.exe",
            ]
        )
    return paths


def chrome_bin() -> str | None:
    """Find Chrome, Chromium, or Edge; support an explicit CHROME_BIN override."""
    configured = os.environ.get("CHROME_BIN")
    if configured:
        configured_path = shutil.which(configured) or configured
        if Path(configured_path).is_file():
            return str(configured_path)

    for name in (
        "chrome.exe",
        "chrome",
        "msedge.exe",
        "msedge",
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        path = shutil.which(name)
        if path:
            return path

    for path in _candidate_paths():
        if path.is_file():
            return str(path)
    return None


def render_html(url: str, timeout: int = 35) -> str:
    """Render a JavaScript page with a locally installed Chromium browser."""
    binary = chrome_bin()
    if not binary:
        raise FarsNewsError(
            "unsupported",
            "This page needs JavaScript, but Chrome, Chromium, or Edge was not found. "
            "Install one of them or set CHROME_BIN to its executable path.",
            source_url=url,
            status_code=501,
        )

    with tempfile.TemporaryDirectory(
        prefix="fars-chrome-", ignore_cleanup_errors=True
    ) as tmp:
        cmd = [
            binary,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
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
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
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
                f"Could not start the browser to render this page: {exc}",
                source_url=url,
                status_code=501,
            ) from exc

    html = completed.stdout or ""
    if not html.strip() or len(html) < 500:
        detail = (completed.stderr or "").strip()
        if detail:
            detail = f" Browser output: {detail[-500:]}"
        raise FarsNewsError(
            "website_unavailable",
            "The browser rendered an empty document for this Fars News page."
            + detail,
            source_url=url,
            status_code=503,
        )
    return html
