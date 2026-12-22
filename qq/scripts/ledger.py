"""token 账本：谁花了多少、花在哪儿、缓存命中多少。

存在 `DaFeiYu/self/memory/ledger.db`（和 memory.db 同目录，备份一起走）：
- calls：一次模型调用一行（ts / day / kind / in_miss / in_hit / out）
- 三个数直接来自 AstrBot 的 `resp.usage`（TokenUsage: input_other / input_cached / output），
  **不估算**；拿不到 usage 的调用不记账（宁缺毋滥，账本不能自欺）。

用途：
- `record()`      任何插件都能记一笔（reply / mood / summarize / dream / proactive / bili …）
- `summary_text()` 给 /账单 用
- `over_budget()` 给降级用：日预算烧完，主动搭话、心情判断这些非必要调用先停

设计取舍（抄自 astrbot_plugin_qqmind 的 core/budget.py，但落 sqlite 不落 JSON）：
- 记账失败绝不炸消息链：全部 try/except，只 warning
- 日期用本地时区自然日，跨天不清表（查询时按 day 过滤，历史永远可查）
- 只记「实际用了多少」，不记「估算省了多少」——后者容易变成安慰剂
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DAFEIYU = Path(__file__).resolve().parents[2]     # DaFeiYu/
DB_PATH = DAFEIYU / "self" / "memory" / "ledger.db"
STATE_PATH = DAFEIYU / "qq" / "astrbot" / "data" / "plugin_data" / "dafeiyu_ledger" / "state.json"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       REAL NOT NULL,
    day      TEXT NOT NULL,
    kind     TEXT NOT NULL DEFAULT 'reply',
    in_miss  INTEGER NOT NULL DEFAULT 0,
    in_hit   INTEGER NOT NULL DEFAULT 0,
    out      INTEGER NOT NULL DEFAULT 0,
    model    TEXT NOT NULL DEFAULT '',
    note     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_calls_day ON calls(day, kind);
CREATE INDEX IF NOT EXISTS idx_calls_ts ON calls(ts);
"""


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    return conn


@contextmanager
def _db():
    """一次调用一个连接，用完必关。

    注意 `with sqlite3.connect(...)` 只提交事务、**不关连接**；拿它当清理用会
    泄漏句柄（Windows 上表现为 db/wal 文件删不掉、句柄越积越多）。
    """
    conn = _conn()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def record(kind: str, *, in_miss: int = 0, in_hit: int = 0, out: int = 0,
           model: str = "", note: str = "") -> bool:
    """记一笔。全 0 的调用不记（没有 usage 的辅助调用别来污染账本）。"""
    in_miss, in_hit, out = int(in_miss or 0), int(in_hit or 0), int(out or 0)
    if in_miss <= 0 and in_hit <= 0 and out <= 0:
        return False
    try:
        now = time.time()
        with _db() as conn:
            conn.execute(
                "INSERT INTO calls(ts, day, kind, in_miss, in_hit, out, model, note)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (now, _today(), (kind or "reply")[:20], max(0, in_miss),
                 max(0, in_hit), max(0, out), (model or "")[:40], (note or "")[:80]))
        return True
    except Exception as exc:  # noqa: BLE001
        try:
            from astrbot.api import logger
            logger.warning(f"[ledger] 记账失败（不影响对话）: {exc!r}")
        except Exception:  # noqa: BLE001
            print(f"[ledger] 记账失败: {exc!r}")
        return False


def record_usage(kind: str, resp, *, model: str = "", note: str = "") -> bool:
    """从 LLMResponse 上取 usage 记账；没有 usage 就跳过。"""
    usage = getattr(resp, "usage", None)
    if usage is None:
        return False
    return record(
        kind,
        in_miss=int(getattr(usage, "input_other", 0) or 0),
        in_hit=int(getattr(usage, "input_cached", 0) or 0),
        out=int(getattr(usage, "output", 0) or 0),
        model=model,
        note=note,
    )


# ---------- 查 ----------
def totals(day: str | None = None) -> dict:
    """某天（默认今天）按 kind 汇总：{kind: {in_miss,in_hit,out,calls}}。"""
    day = day or _today()
    out: dict[str, dict] = {}
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT kind, COUNT(*), SUM(in_miss), SUM(in_hit), SUM(out)"
                " FROM calls WHERE day=? GROUP BY kind", (day,)).fetchall()
    except Exception:  # noqa: BLE001
        return out
    for kind, n, miss, hit, gen in rows:
        out[kind] = {"calls": int(n or 0), "in_miss": int(miss or 0),
                     "in_hit": int(hit or 0), "out": int(gen or 0)}
    return out


def totals_by_day(days: int = 7) -> list[tuple[str, int, int, int]]:
    """最近 N 天（含今天）：[(day, in_miss, in_hit, out), ...] 新→旧。"""
    try:
        with _db() as conn:
            rows = conn.execute(
                "SELECT day, SUM(in_miss), SUM(in_hit), SUM(out) FROM calls"
                " GROUP BY day ORDER BY day DESC LIMIT ?", (max(1, int(days)),)).fetchall()
    except Exception:  # noqa: BLE001
        return []
    return [(r[0], int(r[1] or 0), int(r[2] or 0), int(r[3] or 0)) for r in rows]


def used_today() -> int:
    t = totals()
    return sum(v["in_miss"] + v["in_hit"] + v["out"] for v in t.values())


def hit_ratio(in_miss: int, in_hit: int) -> float:
    total = int(in_miss) + int(in_hit)
    return (int(in_hit) / total) if total > 0 else 0.0


# ---------- 预算 ----------
def get_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def set_state(**kw) -> None:
    state = get_state()
    state.update(kw)
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def daily_budget() -> int:
    try:
        return max(0, int(get_state().get("daily_budget") or 0))
    except (TypeError, ValueError):
        return 0


def over_budget() -> bool:
    """日预算烧完 = True。0 表示不限制（默认，别突然掐断）。"""
    limit = daily_budget()
    return limit > 0 and used_today() >= limit


def remaining() -> int | None:
    limit = daily_budget()
    if limit <= 0:
        return None
    return max(0, limit - used_today())


# ---------- 格式化 ----------
def _k(n: int) -> str:
    n = int(n or 0)
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def summary_text(days: int = 7) -> str:
    """给 /账单 看的纯文本。"""
    today = totals()
    lines = [f"【今日 {_today()}】"]
    if not today:
        lines.append("（今天还没有记到调用）")
    else:
        tm = sum(v["in_miss"] for v in today.values())
        th = sum(v["in_hit"] for v in today.values())
        to = sum(v["out"] for v in today.values())
        lines.append(f"合计 {_k(tm + th + to)} tok（入 {_k(tm + th)} / 出 {_k(to)}），"
                     f"缓存命中 {hit_ratio(tm, th) * 100:.0f}%")
        for kind, v in sorted(today.items(), key=lambda kv: -(kv[1]["in_miss"] + kv[1]["in_hit"])):
            total = v["in_miss"] + v["in_hit"] + v["out"]
            lines.append(
                f"  {kind:<10} {_k(total):>6}  "
                f"（命中 {hit_ratio(v['in_miss'], v['in_hit']) * 100:>3.0f}%，{v['calls']} 次）")
    limit = daily_budget()
    if limit > 0:
        left = remaining() or 0
        lines.append(f"预算 {_k(limit)}，剩 {_k(left)}"
                     + ("（已熔断：非必要调用暂停）" if left <= 0 else ""))
    else:
        lines.append("预算：未设上限（/账单 预算 300000 可设）")

    rows = totals_by_day(days)
    if rows:
        lines.append(f"\n【最近 {len(rows)} 天】")
        for day, miss, hit, gen in rows:
            lines.append(f"  {day}  {_k(miss + hit + gen):>7}"
                         f"（入 {_k(miss + hit)} / 出 {_k(gen)}，"
                         f"命中 {hit_ratio(miss, hit) * 100:.0f}%）")
    return "\n".join(lines)
