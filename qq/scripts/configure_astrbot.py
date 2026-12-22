"""Apply the 大肥鱼 configuration to the local AstrBot installation.

Idempotent: reads astrbot/data/cmd_config.json, patches the fields this
deployment cares about, writes it back, and ensures the persona row exists in
data/data_v4.db.  Run it while AstrBot is stopped.

    python scripts/configure_astrbot.py --api-key sk-xxxx
    python scripts/configure_astrbot.py --api-base http://127.0.0.1:8317/v1 --api-key mock
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BOT = ROOT / "astrbot"
CFG = BOT / "data" / "cmd_config.json"
DB = BOT / "data" / "data_v4.db"
PERSONA_FILE = ROOT.parent / "self" / "persona.md"

PLATFORM_ID = "qq-napcat"
PROVIDER_ID = "deepseek"
PERSONA_ID = "dafeiyu"
DEFAULT_PASSWORD = "DaFeiYu2026"
DEFAULT_API_BASE = "https://api.deepseek.com/v1"
TTS_ENABLE = os.environ.get("DAFEIYU_TTS", "1") == "1"


def hash_password(raw: str) -> tuple[str, str]:
    """Return (md5_legacy, pbkdf2) hashes compatible with AstrBot's verifier."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode(), bytes.fromhex(salt), 600_000).hex()
    return hashlib.md5(raw.encode()).hexdigest(), f"pbkdf2_sha256$600000${salt}${digest}"


def patch_config(api_key: str, password: str, model: str, api_base: str) -> dict:
    cfg = json.loads(CFG.read_text(encoding="utf-8-sig"))

    dash = cfg.setdefault("dashboard", {})
    md5_pw, pbkdf2_pw = hash_password(password)
    dash.update({
        "enable": True,
        "host": "127.0.0.1",
        "port": int(os.environ.get("DAFEIYU_DASH_PORT", dash.get("port", 6185))),
        "username": os.environ.get("DAFEIYU_DASH_USER", dash.get("username", "astrbot")),
        "password": md5_pw,
        "pbkdf2_password": pbkdf2_pw,
        "password_storage_upgraded": True,
        "password_change_required": False,
    })

    cfg["platform"] = [{
        "id": PLATFORM_ID,
        "type": "aiocqhttp",
        "enable": True,
        "ws_reverse_host": "127.0.0.1",
        "ws_reverse_port": int(os.environ.get("DAFEIYU_WS_PORT", 6199)),
        "ws_reverse_token": "",
    }]

    # AstrBot >= 4.25 splits "provider" (model + switch) from "provider_sources"
    # (endpoint + credentials).  Write that shape directly so no migration runs.
    cfg["provider_sources"] = [{
        "id": "deepseek_source",
        "provider": "deepseek",
        "type": "openai_chat_completion",
        "provider_type": "chat_completion",
        "key": [api_key] if api_key else [],
        "api_base": api_base,
        "timeout": 120,
        "proxy": "",
        "custom_headers": {},
    }]
    cfg["provider"] = [{
        "id": PROVIDER_ID,
        "enable": bool(api_key),
        "model": model,
        "provider_source_id": "deepseek_source",
        "modalities": [],
        "custom_extra_body": {},
    }, {
        # Edge TTS：免费、不需要 key，只要求 venv 里有 edge-tts 包 + PATH 上有 ffmpeg
        "id": "edge_tts",
        "provider": "microsoft",
        "type": "edge_tts",
        "provider_type": "text_to_speech",
        "enable": TTS_ENABLE,
        "edge-tts-voice": os.environ.get("DAFEIYU_TTS_VOICE", "zh-CN-XiaoxiaoNeural"),
        "rate": os.environ.get("DAFEIYU_TTS_RATE", "-12%"),
        "volume": "+0%",
        "pitch": os.environ.get("DAFEIYU_TTS_PITCH", "-4Hz"),
        "timeout": 30,
    }]

    runner = cfg.setdefault("agent_runner", {})
    runner["runner_type"] = "local"
    conf = runner.setdefault("config", {})
    conf.setdefault("model", {})["provider_id"] = PROVIDER_ID
    conf.setdefault("persona", {})["persona_id"] = PERSONA_ID

    ps = cfg.setdefault("provider_settings", {})
    ps["enable"] = True
    ps["streaming_response"] = True

    tts = cfg.setdefault("provider_tts_settings", {})
    tts.update({
        "enable": TTS_ENABLE,
        "provider_id": "edge_tts" if TTS_ENABLE else "",
        "dual_output": True,          # 文字 + 语音一起发
        "use_file_service": False,
        "trigger_probability": float(os.environ.get("DAFEIYU_TTS_P", "0.35")),
    })

    ps_cfg = cfg.setdefault("platform_settings", {})
    ps_cfg["enable_id_white_list"] = False
    ps_cfg["reply_with_mention"] = False

    ltm = cfg.setdefault("provider_ltm_settings", {})
    ltm.setdefault("active_reply", {}).update({
        "enable": os.environ.get("DAFEIYU_ACTIVE_REPLY", "1") == "1",
        "method": "possibility_reply",
        "possibility_reply": float(os.environ.get("DAFEIYU_ACTIVE_REPLY_P", "0.12")),
        "whitelist": [],
    })

    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=4) + "\n", encoding="utf-8-sig")
    return cfg


def ensure_persona() -> str:
    prompt = PERSONA_FILE.read_text(encoding="utf-8").strip()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    con = sqlite3.connect(DB)
    try:
        row = con.execute("select id from personas where persona_id = ?", (PERSONA_ID,)).fetchone()
        if row:
            con.execute(
                "update personas set system_prompt = ?, updated_at = ? where persona_id = ?",
                (prompt, now, PERSONA_ID))
            action = "updated"
        else:
            con.execute(
                "insert into personas (created_at, updated_at, persona_id, system_prompt,"
                " begin_dialogs, tools, skills, custom_error_message, folder_id, sort_order)"
                " values (?, ?, ?, ?, '[]', 'null', 'null', null, null, 0)",
                (now, now, PERSONA_ID, prompt))
            action = "created"
        con.commit()
    finally:
        con.close()
    return action


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-key", default=os.environ.get("DAFEIYU_API_KEY", ""))
    ap.add_argument("--api-base", default=os.environ.get("DAFEIYU_API_BASE", DEFAULT_API_BASE))
    ap.add_argument("--password", default=os.environ.get("DAFEIYU_DASH_PASSWORD", DEFAULT_PASSWORD))
    ap.add_argument("--model", default=os.environ.get("DAFEIYU_MODEL", "deepseek-chat"))
    args = ap.parse_args()

    if not CFG.exists():
        raise SystemExit(f"missing {CFG}; run `astrbot init` / `astrbot run` once first")
    if not DB.exists():
        raise SystemExit(f"missing {DB}; run `astrbot run` once first")

    cfg = patch_config(args.api_key.strip(), args.password, args.model, args.api_base.rstrip("/"))
    action = ensure_persona()

    print(f"config written: {CFG}")
    print(f"  persona : {PERSONA_ID} ({action})")
    print(f"  provider: {PROVIDER_ID} / {args.model} / "
          f"{'key set' if args.api_key else 'NO KEY -> provider disabled'} / {args.api_base}")
    print(f"  platform: aiocqhttp reverse WS 127.0.0.1:{cfg['platform'][0]['ws_reverse_port']}")
    print(f"  webui   : http://127.0.0.1:{cfg['dashboard']['port']}  "
          f"{cfg['dashboard']['username']} / {args.password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
