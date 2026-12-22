"""A tiny OpenAI-compatible chat endpoint used to verify the QQ pipeline offline.

It answers every /v1/chat/completions call with a short canned 大肥鱼 line that
echoes the user's text, so you can prove "OneBot event -> AstrBot -> provider ->
reply -> send_group_msg" without spending a real API key.

Each request also dumps the system prompt it received to
``data/logs/last_system_prompt.txt`` (that is where the 大肥鱼 persona shows up).

    python scripts/mock_llm.py [port]
"""
from __future__ import annotations

import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LOG = Path(__file__).resolve().parent.parent / "data" / "logs"


def last_user_text(payload: dict) -> str:
    for msg in reversed(payload.get("messages") or []):
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = [c.get("text", "") for c in content if isinstance(c, dict)]
            return " ".join(p for p in parts if p)
    return ""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _json(self, obj: dict, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/").endswith("/models"):
            self._json({"object": "list", "data": [
                {"id": "deepseek-chat", "object": "model", "owned_by": "mock"}]})
        else:
            self._json({"ok": True})

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        text = re.sub(r"\s+", " ", last_user_text(payload)).strip()[:40]
        reply = "咕噜咕噜，本鱼听见了：" + text + "（mock）"
        model = payload.get("model", "deepseek-chat")
        cid = f"chatcmpl-mock-{int(time.time())}"

        system = next((m.get("content", "") for m in payload.get("messages") or []
                       if m.get("role") == "system"), "")
        if not isinstance(system, str):
            system = json.dumps(system, ensure_ascii=False)
        LOG.mkdir(parents=True, exist_ok=True)
        (LOG / "last_system_prompt.txt").write_text(system, encoding="utf-8")
        with (LOG / "mock_llm.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"messages": len(payload.get("messages") or []),
                                 "system_len": len(system),
                                 "user": text}, ensure_ascii=False) + "\n")
        print(f"[mock] system {len(system)} chars, head={system[:60]!r}", flush=True)

        if not payload.get("stream"):
            self._json({
                "id": cid, "object": "chat.completion", "created": int(time.time()), "model": model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": reply},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
            })
            print(f"[mock] replied: {reply}", flush=True)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        def chunk(delta: dict, finish: str | None = None) -> None:
            data = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()),
                    "model": model, "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            self.wfile.write(f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()

        chunk({"role": "assistant", "content": ""})
        for piece in re.findall(r".{1,6}", reply):
            chunk({"content": piece})
            time.sleep(0.02)
        chunk({}, "stop")
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        print(f"[mock] streamed: {reply}", flush=True)

    def log_message(self, fmt: str, *args) -> None:  # noqa: D401
        pass


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8317
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"mock OpenAI endpoint on http://127.0.0.1:{port}/v1", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
