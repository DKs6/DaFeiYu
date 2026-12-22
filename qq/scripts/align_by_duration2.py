"""方案1（放宽版）：按时长给每条官方台词找最匹配的音频段（1 或 2 个切片拼起来）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SLICES = ROOT / "cache" / "ft_slices"
LINES = ROOT / "cache" / "fururu_lines.json"
OUT = ROOT / "docs" / "ref-pairs.json"
RATE = 5.8
TOL = 0.30


def cn_len(s: str) -> int:
    return len(re.sub(r"[^\u4e00-\u9fa5]", "", s))


def load_lines() -> list[tuple[str, str]]:
    raw = json.loads(LINES.read_text(encoding="utf-8"))
    out = []
    for ln in raw:
        m = re.match(r"\|(\w+)_tx_s\s*=\s*(.+)", ln)
        if not m:
            continue
        text = m.group(2).strip()
        if 6 <= cn_len(text) <= 45:
            out.append((re.sub(r"_\d+$", "", m.group(1)), text))
    return out


def build_segments(manifest: list[dict]) -> list[dict]:
    segs = []
    for bvid in ("BV1Js8Tz5EyX", "BV1wn8XzyEA4"):
        rows = sorted([m for m in manifest if m["bvid"] == bvid], key=lambda m: m["start"])
        for i, m in enumerate(rows):
            segs.append({"bvid": bvid, "files": [m["file"]], "secs": m["secs"],
                         "start": m["start"]})
            if i + 1 < len(rows) and rows[i + 1]["start"] - (m["start"] + m["secs"]) < 1.0:
                total = m["secs"] + rows[i + 1]["secs"]
                if total <= 10:
                    segs.append({"bvid": bvid, "files": [m["file"], rows[i + 1]["file"]],
                                 "secs": round(total, 2), "start": m["start"]})
    return segs


def main() -> int:
    lines = load_lines()
    manifest = json.loads((SLICES / "manifest.json").read_text(encoding="utf-8"))
    segs = build_segments(manifest)
    print(f"台词 {len(lines)} 条 | 可配音频段 {len(segs)} 个")

    used: set[str] = set()
    pairs = []
    for title, text in lines:
        expect = cn_len(text) / RATE
        best, best_err = None, 9.9
        for s in segs:
            if s["bvid"] in used or any(f in used for f in s["files"]):
                continue
            err = abs(s["secs"] - expect)
            if err < best_err:
                best, best_err = s, err
        if best and best_err <= TOL:
            used.add(best["bvid"])
            used.update(best["files"])
            pairs.append({"files": best["files"], "secs": best["secs"], "text": text,
                          "title": title, "err": round(best_err, 2), "expect": round(expect, 2)})

    pairs.sort(key=lambda p: p["err"])
    OUT.write_text(json.dumps(pairs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n配到 {len(pairs)} 条 → {OUT}")
    for p in pairs[:12]:
        print(f"  {','.join(p['files'])} {p['secs']}s 预期{p['expect']}s err={p['err']} "
              f"[{p['title']}] {p['text'][:28]}")
    total = sum(p["secs"] for p in pairs)
    print(f"\n合计 {total:.1f} 秒（{total/60:.1f} 分钟）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
