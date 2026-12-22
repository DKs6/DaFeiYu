r"""qqmind 借鉴改造的离线自测（不连 QQ、不改线上数据）。

覆盖：
  1. P0-A 注入走临时 part（system prompt 不被改、重试不重复）
  2. P0-B 账本记账 / 汇总 / 预算熔断
  3. P1-C 日记三层（标题 + 二字组检索 + 按需展开）
  4. P1-D 压缩容错（截断 salvage / 退避 / 合法空）
  5. P2-E 分条（宽度感知 / 颜文字不断行 / 硬截断）

用法：
    qq\astrbot\.venv\Scripts\python.exe qq\scripts\test_qqmind_borrow.py
"""
from __future__ import annotations

import importlib.util
import gc
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DAFEIYU = Path(__file__).resolve().parent.parent.parent
PLUGINS = DAFEIYU / "qq" / "astrbot" / "data" / "plugins"

FAILED: list[str] = []


def check(name: str, ok: bool, detail=None) -> None:
    print(f"{'✅' if ok else '❌'} {name}" + (f"  {detail}" if detail is not None and not ok else ""))
    if not ok:
        FAILED.append(name)


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- 1. P0-A 注入 ----------
def test_injection() -> None:
    mem = load("dafeiyu_memory_main", PLUGINS / "dafeiyu_memory" / "main.py")

    class FakeReq:
        def __init__(self):
            self.system_prompt = "BASE-PROMPT"
            self.extra_user_content_parts = []

    req = FakeReq()
    mem.Memory._inject_as_temp_part(req, "记忆内容")
    ok_temp = (req.system_prompt == "BASE-PROMPT"
               and len(req.extra_user_content_parts) == 1
               and getattr(req.extra_user_content_parts[0], "_no_save", False) is True
               and mem.MEMORY_TAG in req.extra_user_content_parts[0].text)
    check("P0-A 注入不改 system_prompt 且标为临时", ok_temp)

    mem.Memory._inject_as_temp_part(req, "记忆内容")
    check("P0-A 工具循环重复触发不叠加", len(req.extra_user_content_parts) == 1)

    req2 = FakeReq()
    mem.Memory._inject_into_system(req2, "记忆内容")
    mem.Memory._inject_into_system(req2, "记忆内容")
    check("P0-A 回滚路径（system）带 marker 且不重复",
          req2.system_prompt.count("dafeiyu-memory:start") == 1
          and req2.system_prompt.count("记忆内容") == 1)


# ---------- 2. P0-B 账本 ----------
def test_ledger() -> None:
    ledger = load("dafeiyu_ledger_lib", DAFEIYU / "qq" / "scripts" / "ledger.py")
    # 沙箱/只读环境下系统临时目录可能不可写，统一放 backups 下（跑完删库）
    tmp = DAFEIYU / "backups" / "qqmind-selftest"
    tmp.mkdir(parents=True, exist_ok=True)
    for f in tmp.glob("ledger*"):
        f.unlink(missing_ok=True)
    ledger.DB_PATH = tmp / "ledger.db"
    ledger.STATE_PATH = tmp / "state.json"

    ledger.record("reply", in_miss=1000, in_hit=3000, out=200)
    ledger.record("mood", in_miss=80, in_hit=20, out=10)
    ledger.record("reply", in_miss=0, in_hit=0, out=0)     # 无 usage 的调用不该记
    t = ledger.totals()
    check("P0-B 按 kind 汇总", t.get("reply", {}).get("in_hit") == 3000
          and t.get("mood", {}).get("out") == 10 and "reply" in t)
    check("P0-B 全 0 调用不入账", sum(v["calls"] for v in t.values()) == 2)
    check("P0-B 缓存命中率", abs(ledger.hit_ratio(1000, 3000) - 0.75) < 1e-9)

    ledger.set_state(daily_budget=5000)
    check("P0-B 预算未超", ledger.over_budget() is False and ledger.remaining() == 690)
    ledger.record("reply", in_miss=2000, in_hit=0, out=0)
    check("P0-B 预算超了会熔断", ledger.over_budget() is True and ledger.remaining() == 0)
    text = ledger.summary_text(7)
    check("P0-B 账单文本含命中率与预算", "缓存命中" in text and "预算" in text, text[:120])
    for f in tmp.glob("ledger*"):
        f.unlink(missing_ok=True)
    (tmp / "state.json").unlink(missing_ok=True)


def test_diary() -> None:
    """P1-C：跑在 memory.db 副本上，不动线上记忆。"""
    mem = load("dafeiyu_memory_main_diary", PLUGINS / "dafeiyu_memory" / "main.py")
    tmp = DAFEIYU / "backups" / "qqmind-selftest"
    tmp.mkdir(parents=True, exist_ok=True)
    copy = tmp / "memory.db"
    for f in (copy, Path(str(copy) + "-wal"), Path(str(copy) + "-shm")):
        f.unlink(missing_ok=True)
    with closing(sqlite3.connect(DAFEIYU / "self" / "memory" / "memory.db")) as src, \
            closing(sqlite3.connect(copy)) as dst:
        src.backup(dst)

    m = object.__new__(mem.Memory)
    m.db_path = copy
    m.config = {"owner_id": "2868452967"}
    m._init_db()

    with closing(sqlite3.connect(copy)) as c:
        ver = c.execute("PRAGMA user_version").fetchone()[0]
        rows = c.execute("SELECT day, title, grams FROM days").fetchall()
    check("P1-C schema 升到 v5", ver == 5, ver)
    check("P1-C 老日记补上了标题与二字组",
          bool(rows) and all(r[1] and r[2] for r in rows), rows[:1])

    m.add_day("2026-11-02", "今天跟主人聊了鸣潮的新版本，火羽在直播里唱歌",
              {"videos": 3})
    hit = m.search_days("鸣潮", 3)
    check("P1-C 关键词能翻到日记", any(r["day"] == "2026-11-02" for r in hit), hit[:1])
    check("P1-C 标题自动取第一句", bool(hit) and "鸣潮" in hit[0]["title"] + hit[0]["text"])

    m.add_day("2026-11-02", "改成聊 Java 课和作业")
    old = m.search_days("火羽", 3)
    new = m.search_days("Java", 3)
    check("P1-C 改日记后索引同步（旧词消失/新词命中）",
          not any(r["day"] == "2026-11-02" for r in old)
          and any(r["day"] == "2026-11-02" for r in new), (old, new))

    idx = m.diary_index(8)
    check("P1-C 目录只放日期+标题", "11-02" in idx and len(idx.splitlines()) <= 8, idx)

    m._init_db()          # 每次启动都会跑一遍：必须是幂等的
    with closing(sqlite3.connect(copy)) as c:
        ver2 = c.execute("PRAGMA user_version").fetchone()[0]
    check("P1-C 迁移可重复执行（v5 幂等）", ver2 == 5 and bool(m.search_days("Java", 3)), ver2)

    # 插件里的 `with self._conn() as conn:` 只提交不关连接（老代码就这样），
    # Windows 上文件句柄要等 GC 才释放，删副本前先收一次
    gc.collect()
    for f in (copy, Path(str(copy) + "-wal"), Path(str(copy) + "-shm")):
        try:
            f.unlink(missing_ok=True)
        except PermissionError:
            pass


def test_compress() -> None:
    """P1-D：解析容错 / 合法空 / 续批落盘 / 批次预算。"""
    mem = load("dafeiyu_memory_main_compress", PLUGINS / "dafeiyu_memory" / "main.py")
    parse = mem.Memory._parse_summary

    ok = parse('[{"key":"","text":"主人今天说喜欢火羽","importance":0.6,"confidence":0.9}]')
    check("P1-D 正常 JSON", isinstance(ok, list) and len(ok) == 1, ok)
    check("P1-D 合法空数组不当失败", parse("[]") == [])
    check("P1-D 坏 JSON 判失败（要重试）", parse('{"a": ') is None)
    trunc = ('[{"key":"","text":"主人今天说喜欢火羽","importance":0.6,"confidence":0.9},'
             '{"key":"","text":"他答应了周末')
    salvaged = parse(trunc)
    check("P1-D 截断能捞回完整对象",
          isinstance(salvaged, list) and len(salvaged) == 1, salvaged)
    legacy = parse("主人喜欢火羽\n他今天很累")
    check("P1-D 非 JSON 仍走一行一条兜底",
          isinstance(legacy, list) and len(legacy) == 2, legacy)

    fit = mem.Memory._fit_batch(["新三条", "新二条", "新一条"])   # 新→旧
    check("P1-D 批次交给模型时是旧→新", fit == ["新一条", "新二条", "新三条"], fit)

    tmp = DAFEIYU / "backups" / "qqmind-selftest"
    tmp.mkdir(parents=True, exist_ok=True)
    copy = tmp / "memory-d.json"
    copy.unlink(missing_ok=True)
    m = object.__new__(mem.Memory)
    m.db_path = copy
    m.config = {}
    m._init_db()
    m._save_pending_summary(["甲", "乙"])
    check("P1-D 批次能落盘并在重启后读回", m._pending_summary() == ["甲", "乙"],
          m._pending_summary())
    m._clear_pending_summary()
    check("P1-D 成功后可清空批次", m._pending_summary() is None)

    gc.collect()
    try:
        copy.unlink(missing_ok=True)
    except PermissionError:
        pass


def test_human() -> None:
    """P2-E：分条（宽度 / 颜文字 / 封顶）。"""
    hum = load("dafeiyu_human_main", PLUGINS / "dafeiyu_human" / "main.py")
    sp = hum.split_bubbles

    check("P2-E 单句不拆", sp("嗯，我在。") == ["嗯，我在。"], sp("嗯，我在。"))
    two = sp("今天下雨了。你带伞了吗？")
    check("P2-E 按句拆两条", len(two) == 2, two)

    long_sentence = "今天在机房待了一整天" * 5 + "。"
    parts = sp(long_sentence)
    widths = [hum._cols(p) for p in parts]
    check("P2-E 长句折行且每行不超手机宽度",
          len(parts) >= 2 and all(w <= 34 for w in widths), widths)

    kao = "一二三四五六七八九十一二三四五六七（=^ω^=）尾巴"
    kparts = sp(kao)
    balanced = all(p.count("（") == p.count("）") and p.count("(") == p.count(")")
                   for p in kparts)
    check("P2-E 不切进颜文字中间", balanced, kparts)

    many = sp("一。二。三。四。五。六。七。")
    check("P2-E 最多 4 条", len(many) <= 4, many)

    huge = "啊" * 400
    capped = sp(huge)
    check("P2-E 整条有字数硬上限",
          sum(len(p) for p in capped) <= 240 and capped and capped[-1].endswith("…"),
          [len(p) for p in capped])


class _Resp:
    def __init__(self, text: str):
        self.completion_text = text
        self.usage = None


class _Provider:
    def __init__(self, behavior):
        self.behavior = behavior

    async def text_chat(self, **_kw):
        if isinstance(self.behavior, Exception):
            raise self.behavior
        return _Resp(self.behavior)


class _Ctx:
    def __init__(self, provider):
        self.provider = provider

    def get_using_provider(self):
        return self.provider


def test_summarize_flow() -> None:
    """P1-D：失败要留批 + 退避；成功（含合法空）要清批。"""
    import asyncio

    mem = load("dafeiyu_memory_main_flow", PLUGINS / "dafeiyu_memory" / "main.py")
    tmp = DAFEIYU / "backups" / "qqmind-selftest"
    tmp.mkdir(parents=True, exist_ok=True)
    copy = tmp / "memory-flow.db"
    copy.unlink(missing_ok=True)
    with closing(sqlite3.connect(DAFEIYU / "self" / "memory" / "memory.db")) as src, \
            closing(sqlite3.connect(copy)) as dst:
        src.backup(dst)

    m = object.__new__(mem.Memory)
    m.db_path = copy
    m.config = {}
    m._pending_msgs = 0
    m._summarize_fail_until = 0.0
    m._summarize_fail_streak = 0
    m._init_db()

    m.context = _Ctx(_Provider(RuntimeError("boom")))
    asyncio.run(m._summarize())
    check("P1-D 提炼失败后批次留在库里",
          bool(m._pending_summary()) and m._summarize_fail_streak == 1,
          (len(m._pending_summary() or []), m._summarize_fail_streak))
    check("P1-D 失败后进入退避期", m._summarize_fail_until > time.time())

    asyncio.run(m._summarize())          # 退避期内不应再调模型
    check("P1-D 退避期内不重复调用", m._summarize_fail_streak == 1)

    m._summarize_fail_until = 0.0
    m.context = _Ctx(_Provider('{"broken": '))
    asyncio.run(m._summarize())
    check("P1-D 坏输出算失败并继续退避", m._summarize_fail_streak == 2
          and bool(m._pending_summary()), m._summarize_fail_streak)

    m._summarize_fail_until = 0.0
    m.context = _Ctx(_Provider("[]"))
    asyncio.run(m._summarize())
    check("P1-D 合法空输出正常收尾并清批",
          m._pending_summary() is None and m._summarize_fail_streak == 0,
          (m._pending_summary(), m._summarize_fail_streak))

    gc.collect()
    try:
        copy.unlink(missing_ok=True)
    except PermissionError:
        pass


def test_conn_close() -> None:
    """连接用完即关：关掉 GC 后再操作，文件应该能被改名（Windows 上被占用会失败）。"""
    mem = load("dafeiyu_memory_main_conn", PLUGINS / "dafeiyu_memory" / "main.py")
    tmp = DAFEIYU / "backups" / "qqmind-selftest"
    tmp.mkdir(parents=True, exist_ok=True)
    copy = tmp / "memory-conn.db"
    for f in (copy, Path(str(copy) + "-wal"), Path(str(copy) + "-shm")):
        f.unlink(missing_ok=True)
    with closing(sqlite3.connect(DAFEIYU / "self" / "memory" / "memory.db")) as src, \
            closing(sqlite3.connect(copy)) as dst:
        src.backup(dst)

    ok = False
    gc.disable()          # 关掉 GC 兜底：只有显式 close 才算数
    try:
        m = object.__new__(mem.Memory)
        m.db_path = copy
        m.config = {}
        m._init_db()
        m.recall_day("2026-10-31")
        m.diary_index(3)
        m.search_days("测试", 3)
        m.get_self()
        m.recent_days(2)
        m.taste_profile()
        m._recent_tone()
        m.add_day("2026-11-02", "连接测试用的一天")
        moved = copy.with_suffix(".moved")
        moved.unlink(missing_ok=True)
        os.replace(copy, moved)
        ok = True
        moved.unlink(missing_ok=True)
    except PermissionError:
        ok = False
    finally:
        gc.enable()
    check("连接用完即关（memory.db 不再被句柄占住）", ok)

    for f in (Path(str(copy) + "-wal"), Path(str(copy) + "-shm")):
        try:
            f.unlink(missing_ok=True)
        except PermissionError:
            pass


def main() -> int:
    test_injection()
    test_ledger()
    test_diary()
    test_compress()
    test_human()
    test_summarize_flow()
    test_conn_close()
    print()
    if FAILED:
        print(f"失败 {len(FAILED)} 项：{FAILED}")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
