"""A fake NapCat/OneBot v11 client for testing without a real QQ account.

It connects to AstrBot's reverse WebSocket (default ws://127.0.0.1:6199/ws) as a
"universal" client, sends one group message that @s the bot, and prints every
API call AstrBot makes back (send_group_msg ...).  That proves the whole chain
OneBot -> AstrBot -> LLM -> OneBot works before a real QQ is attached.

    python tests/fake_onebot.py [--port 6199] [--self-id 10001] [--group 123456] [--text "大肥鱼在吗"]

Run it with the AstrBot venv python (needs `websockets`).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import websockets

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "logs" / "fake_onebot.jsonl"


def event_group_message(self_id: int, group_id: int, user_id: int, text: str,
                        message_id: int = 90001) -> dict:
    return {
        "time": int(time.time()),
        "self_id": self_id,
        "post_type": "message",
        "sub_type": "normal",
        "message_type": "group",
        "message_id": message_id,
        "group_id": group_id,
        "user_id": user_id,
        "message": [
            {"type": "at", "data": {"qq": str(self_id)}},
            {"type": "text", "data": {"text": " " + text}},
        ],
        "raw_message": f"[CQ:at,qq={self_id}] {text}",
        "font": 0,
        "sender": {"user_id": user_id, "nickname": "测试群友", "card": "", "role": "member"},
        "anonymous": None,
    }


async def run(args: argparse.Namespace) -> int:
    url = f"ws://127.0.0.1:{args.port}/ws"
    headers = {"X-Self-ID": str(args.self_id), "X-Client-Role": "universal",
               "User-Agent": "fake-onebot/1.0"}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log = LOG.open("a", encoding="utf-8")

    async with websockets.connect(url, additional_headers=headers) as ws:
        print(f"connected to {url} as {args.self_id}")

        lifecycle = {"time": int(time.time()), "self_id": args.self_id,
                     "post_type": "meta_event", "meta_event_type": "lifecycle",
                     "sub_type": "connect"}
        await ws.send(json.dumps(lifecycle))

        # give AstrBot a moment to register the session, then pretend to chat
        await asyncio.sleep(1.0)
        msg = event_group_message(args.self_id, args.group, args.user_id, args.text)
        await ws.send(json.dumps(msg, ensure_ascii=False))
        print(f"sent group message: {args.text}")

        deadline = time.time() + args.timeout
        replies: list[str] = []
        while time.time() < deadline:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            except websockets.ConnectionClosed:
                print("connection closed by server")
                break
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            log.write(json.dumps(payload, ensure_ascii=False) + "\n")
            log.flush()

            if "action" not in payload:
                continue
            action, params = payload["action"], payload.get("params") or {}
            print(f"<- action {action}: {json.dumps(params, ensure_ascii=False)[:300]}")
            data: dict = {}
            if action == "send_group_msg":
                text = " ".join(seg.get("data", {}).get("text", "") for seg in params.get("message", [])
                                if isinstance(seg, dict) and seg.get("type") == "text")
                replies.append(text)
                data = {"message_id": 12345}
            elif action == "get_login_info":
                data = {"user_id": args.self_id, "nickname": "大肥鱼"}
            elif action == "get_group_list":
                data = [{"group_id": args.group, "group_name": "大肥鱼测试群"}]
            await ws.send(json.dumps({"status": "ok", "retcode": 0, "data": data,
                                      "echo": payload.get("echo")}, ensure_ascii=False))

        if replies:
            print("\nREPLY OK:")
            for r in replies:
                print("  ", r)
            return 0
        print("\nno send_group_msg received (see astrbot/data/logs and run.log)")
        return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=6199)
    ap.add_argument("--self-id", type=int, default=10001)
    ap.add_argument("--group", type=int, default=123456)
    ap.add_argument("--user-id", type=int, default=20002)
    ap.add_argument("--text", default="大肥鱼在吗，出来挨夸")
    ap.add_argument("--timeout", type=float, default=45.0)
    return asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
