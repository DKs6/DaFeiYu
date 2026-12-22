"""方案1：把官方台词按时长和顺序对齐到切片，挑高置信配对做参考。"""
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
RATE = 5.8          # 字/秒（由已知配对校准：21 字 / 3.45 秒 ≈ 6.1）
TOL = 0.8


def load_lines() -> list[tuple[str, str]]:
    raw = json.loads(LINES.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    for ln in raw:
        m = re.match(r"\|(\w+)_tx_s\s*=\s*(.+)", ln)
        if not m:
            continue
        key, text = m.group(1), m.group(2).strip()
        title = re.sub(r"_\d+$", "", key)
        out.append((title, text))
    # 只保留 4~26 字的句子（我们的切片都在 3~8 秒）
    return [(t, x) for t, x in out if 4 <= len(re.sub(r"[^\u4e00-\u9fa5]", "", x)) <= 26]


def align(durs: list[float], texts: list[tuple[str, str]]) -> list[tuple[int, int, float]]:
    """DP 对齐：切片 i 配台词 j，代价 = |时长 - 字数/速率|。"""
    n, m = len(durs), len(texts)
    exp = [len(re.sub(r"[^\u4e00-\u9fa5]", "", t)) / RATE for _, t in texts]
    INF = 1e9
    dp = [[INF] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    skip_slice, skip_line = 1.2, 0.35
    for i in range(n + 1):
        for j in range(m + 1):
            if dp[i][j] >= INF:
                continue
            cur = dp[i][j]
            if i < n and j < m:
                c = cur + abs(durs[i] - exp[j])
                if c < dp[i + 1][j + 1]:
                    dp[i + 1][j + 1] = c
                    back[i + 1][j + 1] = (i, j, "pair")
            if i < n and cur + skip_slice < dp[i + 1][j]:
                dp[i + 1][j] = cur + skip_slice
                back[i + 1][j] = (i, j, "skipC")
            if j < m and cur + skip_line < dp[i][j + 1]:
                dp[i][j + 1] = cur + skip_line
                back[i][j + 1] = (i, j, "skipL")
    pairs, i, j = [], n, m
    while i > 0 or j > 0:
        b = back[i][j]
        if b is None:
            break
        pi, pj, kind = b
        if kind == "pair":
            pairs.append((pi, pj, durs[pi] - exp[pj]))
        i, j = pi, pj
    return list(reversed(pairs))


def main() -> int:
    lines = load_lines()
    print(f"候选台词 {len(lines)} 条")
    manifest = json.loads((SLICES / "manifest.json").read_text(encoding="utf-8"))
    result = []
    for bvid in ("BV1Js8Tz5EyX", "BV1wn8XzyEA4"):
        segs = [m for m in manifest if m["bvid"] == bvid]
        segs.sort(key=lambda m: m["start"])
        if not segs:
            continue
        pairs = align([m["secs"] for m in segs], lines)
        good = 0
        for si, li, err in pairs:
            if abs(err) <= TOL:
                m, (title, text) = segs[si], lines[li]
                result.append({"bvid": bvid, "file": m["file"], "secs": m["secs"],
                               "text": text, "title": title, "err": round(err, 2)})
                good += 1
        print(f"{bvid}: {len(segs)} 段 → 配到 {good} 条（容差 {TOL}s）")
    result.sort(key=lambda r: abs(r["err"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n共 {len(result)} 条候选 → {OUT}")
    for r in result[:12]:
        print(f"  {r['file']} {r['secs']}s err={r['err']:+.2f} [{r['title']}] {r['text'][:30]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
