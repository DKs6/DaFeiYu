"""Check the two BVIDs the user found: silence/BGM profile + candidate refs."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

spec = importlib.util.spec_from_file_location("bfr", ROOT / "scripts" / "build_fururu_refs.py")
bfr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bfr)

BVIDS = ["BV1Js8Tz5EyX", "BV1wn8XzyEA4"]
OUT = ROOT / "docs" / "voice-ref-candidates2"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    kept = []
    for bvid in BVIDS:
        try:
            v = (bili_api._open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").get("data") or {})
        except Exception as exc:  # noqa: BLE001
            print(bvid, "信息获取失败:", exc)
            v = {}
        print(f"\n== {bvid} | {v.get('title','?')[:46]} | {v.get('duration','?')}s | UP {((v.get('owner') or {}).get('name'))}")
        wav = bfr.download(bvid)
        if not wav:
            continue
        x = bfr.to_mono(wav)
        frame = int(bfr.SR * 0.03)
        n = len(x) // frame
        rdb = 20 * np.log10(np.sqrt((x[: n * frame].reshape(n, frame) ** 2).mean(axis=1)) + 1e-9)
        print(f"  整体：{len(x)/bfr.SR:.0f}s 底噪p10={np.percentile(rdb,10):.1f}dB "
              f"中位={np.percentile(rdb,50):.1f}dB  <-45dB 占比 {(rdb < -45).mean()*100:.1f}%")
        segs = bfr.segments(x)
        print(f"  切出 {len(segs)} 段")
        for s, e, rms_db, fill_db in segs:
            secs = (e - s) / bfr.SR
            flag = "✓" if (fill_db < -48 and 3.0 <= secs <= 10.0) else " "
            print(f"    {flag} {secs:4.1f}s RMS={rms_db:6.1f} 安静处={fill_db:6.1f}")
            if fill_db < -48 and 3.0 <= secs <= 10.0:
                kept.append({"bvid": bvid, "start": s / bfr.SR, "secs": secs,
                             "rms_db": float(round(rms_db, 1)), "fill_db": float(round(fill_db, 1)),
                             "x": x[s:e]})
    kept.sort(key=lambda r: -bfr.score(r["rms_db"], r["fill_db"], r["secs"]))
    print(f"\n可用候选 {len(kept)} 条")
    manifest = []
    import wave

    for i, p in enumerate(kept[:10], 1):
        name = f"ref_{i:02d}_{p['bvid']}_{int(p['start'])}s.wav"
        with wave.open(str(OUT / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(bfr.SR)
            w.writeframes(np.clip(p["x"] * 32767, -32767, 32767).astype(np.int16).tobytes())
        manifest.append({"bvid": p["bvid"], "start": round(p["start"], 2),
                         "secs": round(p["secs"], 2), "rms_db": p["rms_db"],
                         "fill_db": p["fill_db"], "file": name})
        print(f"  {name}  {p['secs']:.1f}s 安静处 {p['fill_db']}dB")
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
