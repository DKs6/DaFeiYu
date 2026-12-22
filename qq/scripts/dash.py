"""Tiny AstrBot dashboard API client (login + GET/POST) for setup automation.

    python scripts/dash.py GET /api/plugins/market
    python scripts/dash.py POST /api/plugins/install/url '{"url": "..."}'
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:6185"
USER, PASSWORD = "astrbot", "DaFeiYu2026"


def login() -> str:
    body = json.dumps({"username": USER, "password": PASSWORD}).encode()
    req = urllib.request.Request(BASE + "/api/auth/login", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    payload = data.get("data") or data
    token = payload.get("token") or payload.get("access_token")
    if not token:
        raise SystemExit(f"login failed: {json.dumps(data)[:300]}")
    return token


def call(method: str, path: str, body: dict | None = None) -> dict:
    token = login()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8", "replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        return {"_http_error": exc.code, "body": exc.read().decode("utf-8", "replace")[:800]}


if __name__ == "__main__":
    method = sys.argv[1].upper()
    path = sys.argv[2]
    body = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    print(json.dumps(call(method, path, body), ensure_ascii=False, indent=1))
