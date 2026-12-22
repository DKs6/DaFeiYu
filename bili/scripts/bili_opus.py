"""Look at a dynamic (opus) and its comments — WBI-signed.

    python scripts/bili_opus.py 1261491990076325911
"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    opus = argv[0].split("/opus/")[-1].split("#")[0].split("?")[0]
    oid, ctype = bili_api.resolve_opus(opus)
    print(f"opus {opus} → oid={oid} type={ctype}")
    comments = bili_api.opus_comments(opus, 20)
    print(f"{len(comments)} 条评论")
    for c in comments:
        print(f"  [{c['rpid']}] {c['user']}（{c['mid']}）: {c['text'][:60]}"
              + (f"  ⋯{c['rcount']} 条回复" if c["rcount"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
