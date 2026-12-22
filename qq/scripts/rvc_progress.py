"""读 RVC 的 tensorboard 事件，算训练进度和速度。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "qq" / "rvc" / "repo" / "logs" / "fururu32"


def main() -> int:
    files = sorted(EXP.glob("events.out.tfevents*"), key=lambda p: p.stat().st_mtime)
    if not files:
        print("没有事件文件")
        return 1
    latest = files[-1]
    age = time.time() - latest.stat().st_mtime
    print(f"最新事件文件: {latest.name} | 大小 {latest.stat().st_size/1024:.0f}KB | "
          f"最后写入 {age:.0f}s 前")
    try:
        from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

        acc = EventAccumulator(str(latest), size_guidance={"scalars": 0})
        acc.Reload()
        tags = acc.Tags().get("scalars", [])
        print("标量标签:", tags[:8])
        want = "loss/g/total" if "loss/g/total" in tags else (tags[0] if tags else None)
        if want:
            ev = acc.Scalars(want)
            steps = [e.step for e in ev]
            print(f"{want}: 记录 {len(ev)} 条，最后 step {steps[-1] if steps else '-'}")
            if len(ev) >= 2:
                dt = ev[-1].wall_time - ev[0].wall_time
                ds = ev[-1].step - ev[0].step
                if ds > 0:
                    per_epoch = dt / ds
                    print(f"平均 {per_epoch:.1f} s/epoch，剩余 200-{steps[-1]} epoch ≈ "
                          f"{(200 - steps[-1]) * per_epoch / 3600:.1f} 小时")
    except Exception as exc:  # noqa: BLE001
        print("解析失败:", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
