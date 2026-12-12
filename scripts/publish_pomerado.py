#!/usr/bin/env python3
"""Create Pomerado Cloud read-only tools for farsnews.ir when POMERADO_API_KEY is set.

Requests private visibility after builds. Personal/Free accounts receive
business_account_required; those integrations stay on Pomerado's default visibility.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SPECS = json.loads((ROOT / "pomerado" / "tool_specs.json").read_text(encoding="utf-8"))
API = "https://api.pomerado.ai/v1"


def require_key() -> str:
    key = os.environ.get("POMERADO_API_KEY", "").strip()
    if not key:
        print(
            "POMERADO_API_KEY is not set. Sign in at https://app.pomerado.ai/auth/device "
            "or create a key in the Pomerado Dashboard, then export it.",
            file=sys.stderr,
        )
        sys.exit(2)
    return key


def client(key: str) -> httpx.Client:
    return httpx.Client(
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        timeout=60.0,
    )


def wait_job(http: httpx.Client, job_id: str) -> dict:
    while True:
        res = http.get(f"{API}/jobs/{job_id}")
        res.raise_for_status()
        job = res.json()
        status = job.get("status")
        print(f"  job {job_id} {status} {job.get('message') or ''}", flush=True)
        if status in {"succeeded", "failed", "cancelled"}:
            return job
        if status in {"needs_input", "paused"}:
            raise SystemExit(f"Job {job_id} needs input: {job.get('input_request')}")
        time.sleep(int((job.get("next") or {}).get("call", {}).get("arguments", {}).get("wait_seconds") or 20))


def main() -> None:
    key = require_key()
    http = client(key)
    created = []
    for spec in SPECS["tools"]:
        name = spec["mcp_name"]
        print(f"Building {name}…", flush=True)
        payload = {
            "task": spec["task"],
            "site_url": SPECS["site_url"],
            "start_url": spec["start_url"],
            "effect": "read",
            "example_input": spec.get("example_input") or {},
        }
        if spec.get("other_example_inputs"):
            payload["other_example_inputs"] = spec["other_example_inputs"]
        res = http.post(
            f"{API}/builds",
            json=payload,
            headers={"Idempotency-Key": f"farsnews-reader-{name}"},
        )
        if res.status_code >= 400:
            print(res.text)
            res.raise_for_status()
        job = res.json()
        job = wait_job(http, job["id"])
        if job.get("status") != "succeeded":
            raise SystemExit(f"{name} failed: {job.get('error')}")
        created.append(
            {
                "name": name,
                "tool_id": job.get("tool_id"),
                "integration_id": ((job.get("build") or {}).get("integration_id")),
                "example_result": (job.get("build") or {}).get("example_result"),
            }
        )
    (ROOT / "pomerado" / "publish_result.json").write_text(
        json.dumps(created, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ids = {row["integration_id"] for row in created if row.get("integration_id")}
    print("Created tools:", json.dumps(created, ensure_ascii=False, indent=2))
    if len(ids) == 1:
        integration_id = next(iter(ids))
        info = http.get(f"{API}/integrations/{integration_id}")
        info.raise_for_status()
        print("Integration:", json.dumps(info.json(), ensure_ascii=False, indent=2)[:4000])
        vis = http.put(
            f"{API}/integrations/{integration_id}/visibility",
            json={"visibility": "private"},
        )
        print("Visibility:", vis.status_code, vis.text[:1000])


if __name__ == "__main__":
    main()
