"""校准用：连发几句带指令的请求，打印服务端的“指令相似度”分数。"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
PORT = 9885
TEXTS = [
    ("这个好吃吗？姐姐听着都香。", "用疑问的语气说"),
    ("听话，一会儿吃饭。", "用轻快的语气说"),
    ("喜欢姐姐就多说两句。", "用轻快的语气说"),
    ("哦，那你可真厉害。", "用嘲讽的语气说"),
]


def wait_ready(timeout: float = 400) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as r:
                if json.loads(r.read()).get("ready"):
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(3)
    return False


def main() -> int:
    svc = subprocess.Popen([str(PY), str(ROOT / "qq" / "scripts" / "voice_service.py"),
                            "--port", str(PORT)], cwd=str(ROOT),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace", bufsize=1)
    logs: list[str] = []
    threading.Thread(target=lambda: [logs.append(x.rstrip()) for x in svc.stdout],
                     daemon=True).start()
    try:
        if not wait_ready():
            print("服务没起来")
            for line in logs[-10:]:
                print(line[:160])
            return 2
        for text, instruct in TEXTS:
            body = json.dumps({"text": text, "instruct": instruct, "rvc": False}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{PORT}/tts", data=body,
                                         headers={"Content-Type": "application/json"})
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=600) as resp:
                resp.read()
            print(f"请求完成 {time.time() - t0:.1f}s：{text} | {instruct}")
    finally:
        time.sleep(1)
        svc.terminate()
        time.sleep(1)
        print("---- 服务日志（相似度相关）----")
        for line in logs:
            if "模板" in line or "相似度" in line or "偏离" in line:
                print(line[:170])
        score_log = ROOT / "qq" / "cosyvoice" / "tmp" / "leak_scores.log"
        if score_log.exists():
            print("---- leak_scores.log 末尾 ----")
            for line in score_log.read_text(encoding="utf-8").splitlines()[-8:]:
                print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
