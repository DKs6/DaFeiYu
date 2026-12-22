"""对比同一句话：CosyVoice 原样 / 过 RVC 之后，哪个更能听清。

用 FunASR 转写两段音频，和目标文本算字错误率（CER）。
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "cosyvoice" / "tmp"
TEXT = "那个，说了最后一句。行吧，这个也给你，别再要了。"
ASR_PY = ROOT / "qq" / "gsvi" / ".venv" / "Scripts" / "python.exe"


def synth(tag: str, rvc: bool) -> Path:
    body = json.dumps({"text": TEXT, "instruct": "", "rvc": rvc, "pitch": 0}).encode()
    req = urllib.request.Request("http://127.0.0.1:9882/tts", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = resp.read()
        hdr = {k.lower(): v for k, v in resp.headers.items()}
    path = OUT / f"ab-{tag}.wav"
    path.write_bytes(data)
    print(f"{tag}: {len(data) / 1024:.0f}KB | TTS {hdr.get('x-tts-seconds')}s | "
          f"RVC {hdr.get('x-rvc-seconds')}s | 换声失败={hdr.get('x-rvc-failed')}")
    return path


def transcribe(path: Path) -> str:
    code = f"""
import sys, warnings
warnings.filterwarnings("ignore")
from funasr import AutoModel
m = AutoModel(model="iic/SenseVoiceSmall", disable_update=True, device="cpu")
r = m.generate(input=r"{path}", language="zh", use_itn=True)
print(r[0]["text"])
"""
    env = dict(__import__("os").environ)
    env["MODELSCOPE_CACHE"] = str(ROOT / "qq" / "gsvi" / ".cache" / "modelscope")
    env["MODELSCOPE_HOME"] = env["MODELSCOPE_CACHE"]
    proc = subprocess.run([str(ASR_PY), "-c", code], capture_output=True, text=True,
                          env=env, encoding="utf-8", errors="replace", timeout=900)
    out = (proc.stdout or "").strip().splitlines()
    return out[-1] if out else f"<ASR 失败: {(proc.stderr or '')[-200:]}>"


def cer(ref: str, hyp: str) -> float:
    def norm(s: str) -> str:
        return "".join(ch for ch in s if ch not in "，。！？、,.!? \n\t")

    a, b = norm(ref), norm(hyp)
    if not a:
        return 1.0
    # 简单编辑距离
    dp = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, dp[0] = dp[0], i
        for j, cb in enumerate(b, 1):
            cur = min(dp[j] + 1, dp[j - 1] + 1, prev + (ca != cb))
            prev, dp[j] = dp[j], cur
    return dp[len(b)] / len(a)


def service_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:9882/health", timeout=5) as r:
            return bool(json.loads(r.read()).get("ready"))
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    import time

    proc = None
    if not service_up():
        print("9882 没开，临时起一个（测完自动关）")
        proc = subprocess.Popen([str(ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"),
                                 str(ROOT / "qq" / "scripts" / "voice_service.py"),
                                 "--port", "9882"],
                                cwd=str(ROOT), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        deadline = time.time() + 300
        while time.time() < deadline and not service_up():
            time.sleep(3)
        if not service_up():
            print("临时服务没起来")
            proc.terminate()
            return 2
    try:
        plain = synth("cosy-only", False)
        conv = synth("cosy-rvc", True)
        t1 = transcribe(plain)
        t2 = transcribe(conv)
        print("\n原文:", TEXT)
        print("纯 CosyVoice:", t1, f"| CER {cer(TEXT, t1):.1%}")
        print("再过 RVC   :", t2, f"| CER {cer(TEXT, t2):.1%}")
    finally:
        if proc is not None:
            proc.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
