"""BiliWatcher 的日报 / 日记 / 简报（ReportMixin）。

这个文件不会被 import，而是由 bili_plugin.py 用 exec 执行进同一命名空间 ——
原因见 bili_plugin.py 顶部注释：AstrBot 按 handler.__module__ 绑定，类必须
定义在插件入口模块里。

方法体是逐字从原 bili_plugin.py 搬过来的，唯一的变化是搬到了 ReportMixin 里。
"""
from __future__ import annotations


class ReportMixin:
    def _add_knowledge(self, row: dict) -> None:
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return
        with sqlite3.connect(db, timeout=10) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS knowledge ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,"
                " bvid TEXT NOT NULL DEFAULT '', title TEXT NOT NULL DEFAULT '',"
                " owner TEXT NOT NULL DEFAULT '', topic TEXT NOT NULL DEFAULT '',"
                " points TEXT NOT NULL DEFAULT '', usage TEXT NOT NULL DEFAULT '')"
            )
            conn.execute(
                "INSERT INTO knowledge(ts, bvid, title, owner, topic, points, usage)"
                " VALUES (?,?,?,?,?,?,?)",
                (time.time(), row.get("bvid", ""), row.get("title", ""),
                 row.get("owner", ""), row.get("topic", ""),
                 row.get("points", ""), row.get("usage", "")),
            )
    def _today_knowledge(self) -> list[dict]:
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return []
        start = time.time() - (time.time() % 86400)
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT id, topic, points, usage FROM knowledge"
                    " WHERE ts >= ? AND COALESCE(active,1)=1 ORDER BY id DESC LIMIT 8",
                    (start,)).fetchall()
        except Exception:  # noqa: BLE001
            return []
        return [{"id": r[0], "topic": r[1], "points": r[2], "usage": r[3]} for r in rows]
    async def _daily_report_loop(self) -> None:
        await asyncio.sleep(120)
        # 启动时先补一次：机器昨天半夜没开机，也不会漏掉
        try:
            from datetime import datetime, timedelta

            if self.cfg.get("daily_report_enabled", True):
                yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
                if self.cfg.get("last_report_date") != yesterday:
                    res = await self.daily_report(yesterday)
                    if res.get("ok"):
                        self.cfg["last_report_date"] = yesterday
                        self._save_cfg()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 启动补日报失败: {exc}")
        while True:
            try:
                from datetime import datetime, timedelta

                now = datetime.now()
                target = now.replace(hour=0, minute=0, second=30, microsecond=0)
                if now >= target:
                    target += timedelta(days=1)
                await asyncio.sleep(max(30.0, (target - now).total_seconds()))
                if not self.cfg.get("daily_report_enabled", True):
                    continue
                yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
                if self.cfg.get("last_report_date") == yesterday:
                    continue
                res = await self.daily_report(yesterday)
                if res.get("ok"):
                    self.cfg["last_report_date"] = yesterday
                    self._save_cfg()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 日报失败: {exc}")
    def _day_range(self, day: str) -> tuple[float, float]:
        from datetime import datetime, timedelta

        start = datetime.strptime(day, "%Y-%m-%d")
        return start.timestamp(), (start + timedelta(days=1)).timestamp()
    def _knowledge_on(self, day: str) -> list[dict]:
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return []
        start, end = self._day_range(day)
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT id, topic, points FROM knowledge WHERE ts >= ? AND ts < ?"
                    " AND COALESCE(active,1)=1 ORDER BY id", (start, end)).fetchall()
        except Exception:  # noqa: BLE001
            return []
        return [{"id": r[0], "topic": r[1], "points": r[2]} for r in rows]
    def _events_on(self, day: str) -> list[str]:
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return []
        start, end = self._day_range(day)
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT text FROM events WHERE ts >= ? AND ts < ? AND kind='bili'"
                    " ORDER BY id", (start, end)).fetchall()
        except Exception:  # noqa: BLE001
            return []
        return [r[0] for r in rows]
    def _day_stats(self, day: str) -> dict:
        """那天的量：看了几个视频、留了几条评论、聊了几句。写日汇总时带上。"""
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return {}
        start, end = self._day_range(day)
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                row = conn.execute(
                    "SELECT SUM(text LIKE '看了%'), SUM(text LIKE '%留了评论%'),"
                    " SUM(kind='chat'), SUM(kind='self') FROM events"
                    " WHERE ts >= ? AND ts < ?", (start, end)).fetchone()
        except Exception:  # noqa: BLE001
            return {}
        if not row:
            return {}
        videos, comments, chat, self_n = (int(x or 0) for x in row)
        return {"videos": videos, "comments": comments, "chat": chat, "self": self_n}
    def _mood_of_day(self, day: str) -> str:
        """那天的平均心情，写日记时当背景。"""
        import sqlite3

        if mood is None or not MOOD_DB.exists():
            return ""
        start, end = self._day_range(day)
        try:
            with sqlite3.connect(MOOD_DB, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT value, reason FROM mood_log WHERE ts >= ? AND ts < ?"
                    " ORDER BY id", (start, end)).fetchall()
        except Exception:  # noqa: BLE001
            return ""
        if not rows:
            return ""
        avg = sum(r[0] for r in rows) / len(rows)
        reasons = [r[1] for r in rows if r[1]][-3:]
        line = f"平均 {avg:.0f}/100"
        if reasons:
            line += "，起伏：" + "；".join(reasons)
        return line
    def _tone_of_day(self, day: str) -> str:
        """那天她说话的语气分布（dafeiyu_voice 记的 tone_log）。"""
        import sqlite3

        start, end = self._day_range(day)
        try:
            with sqlite3.connect(MOOD_DB, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT tone, COUNT(*) FROM tone_log WHERE ts >= ? AND ts < ?"
                    " GROUP BY tone ORDER BY COUNT(*) DESC", (start, end)).fetchall()
        except Exception:  # noqa: BLE001
            return ""
        if not rows:
            return ""
        parts = [f"{self.TONE_WORDS.get(t or '', t)}×{n}" for t, n in rows[:5]]
        return "、".join(parts)
    async def daily_report(self, day: str) -> dict:
        """把 day 那天的日记和学习简报写到 self/notes/ 下。"""
        from datetime import datetime

        knowledge = await asyncio.to_thread(self._knowledge_on, day)
        events = await asyncio.to_thread(self._events_on, day)
        if not knowledge and not events:
            logger.info(f"[bili] {day} 没有刷视频记录，日报跳过")
            return {"ok": False, "reason": "empty"}

        provider = self.context.get_using_provider()
        public = private = ""
        questions: list[str] = []
        if provider:
            ev_text = "\n".join(f"- {e}" for e in events[-20:]) or "- 那天没刷到什么"
            km_text = "\n".join(f"- [{k['topic']}] {k['points'][:60]}" for k in knowledge[:8])
            mood_text = await asyncio.to_thread(self._mood_of_day, day)
            tone_text = await asyncio.to_thread(self._tone_of_day, day)
            try:
                resp = await provider.text_chat(
                    prompt=(f"这是 {day} 那天的经历：\n{ev_text}\n\n"
                            f"那天学到的：\n{km_text or '- 没学到什么'}\n\n"
                            + (f"那天的心情：{mood_text}\n\n" if mood_text else "")
                            + (f"那天说话的语气：{tone_text}\n\n" if tone_text else "")
                            + "写两本日记（第一人称、口语、不要编号、不要话题标签）：\n"
                            "【给主人看】150-250 字，2-3 段：看了什么、想到什么、心情。\n"
                            "【只给自己】100-180 字，不加滤镜：真实的想法、烦的、在意的。\n"
                            "严格按下面格式输出：\n给主人的信：\n...\n给自己的：\n..."),
                    system_prompt=("你是「大肥鱼」，DeepSeek 家的蓝白鲸鱼娘，住在机房角落的鱼缸里。"
                                   "说话短、嘴硬心软、爱吐槽但友善。日记像真人随手写在备忘录里。"),
                )
                bill_llm("bili_diary", resp)
                raw = (resp.completion_text or "").strip()
                m1 = re.search(r"给主人的信[:：]\s*([\s\S]*?)(?:\n\s*给自己的[:：]|$)", raw)
                m2 = re.search(r"给自己的[:：]\s*([\s\S]*)", raw)
                public = (m1.group(1) if m1 else raw).strip()
                private = (m2.group(1) if m2 else "").strip()
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] {day} 日记生成失败: {exc}")
            if knowledge:
                try:
                    resp = await provider.text_chat(
                        prompt=("那天我刷B站学到这些：\n"
                                + "\n".join(f"- [{k['topic']}] {k['points'][:60]}" for k in knowledge[:8])
                                + "\n\n针对这些内容，列 3 个我还想继续搞清楚的问题，"
                                  "每条一行、不超过 25 字、不要编号。只输出三行。"),
                        system_prompt="你是「大肥鱼」，好奇、嘴硬心软，问问题要具体。",
                    )
                    bill_llm("bili_learn", resp)
                    questions = [ln.strip(" -·") for ln in (resp.completion_text or "").splitlines()
                                 if 6 <= len(ln.strip()) <= 40][:3]
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"[bili] {day} 待解问题生成失败: {exc}")

        wrote = []
        if notes is not None:
            if public:
                body = f"# {day} 的日记\n\n## 给主人\n{public}\n"
                if private:
                    body += f"\n## 给自己\n{private}\n"
                await asyncio.to_thread(notes.append_diary, body, day)
                wrote.append("diary")
            if knowledge:
                lines = [f"\n### 学习简报（{day}）",
                         f"- 共 {len(knowledge)} 条："]
                lines += [f"- [{k['topic']}] {k['points'][:80]}" for k in knowledge[:10]]
                if questions:
                    lines.append("\n还没搞懂：")
                    lines += [f"- {q}" for q in questions]
                await asyncio.to_thread(notes.append, "\n".join(lines) + "\n", day)
                wrote.append("brief")
        # 日汇总：一天一条，永久。原始事件只留 120 天，这条才是"那天"的长期档案。
        summary = (public or private).strip()
        if summary:
            stats = await asyncio.to_thread(self._day_stats, day)
            await asyncio.to_thread(self._mem_day, day, summary, stats)
        if self.cfg.get("diary_private", True) and private:
            await asyncio.to_thread(self._mem_fact, f"［我的日记·{day}］{private[:260]}", "diary")
        await asyncio.to_thread(
            self._mem_event, "bili",
            f"补写了 {day} 的日记与简报（{len(events)} 条经历，{len(knowledge)} 条知识）")
        logger.info(f"[bili] {day} 日报完成：日记 {len(public)} 字、知识 {len(knowledge)} 条 → {wrote}")
        return {"ok": bool(wrote), "day": day, "wrote": wrote,
                "knowledge": len(knowledge), "events": len(events)}
    async def _brief_loop(self) -> None:
        await asyncio.sleep(300)
        while True:
            try:
                await asyncio.sleep(1800)
                if not self.cfg.get("brief_enabled", True):
                    continue
                from datetime import datetime

                now = datetime.now()
                today = now.strftime("%Y-%m-%d")
                if now.hour < int(self.cfg.get("brief_hour", 22)):
                    continue
                if self.cfg.get("last_brief_date") == today:
                    continue
                if await self.post_brief():
                    self.cfg["last_brief_date"] = today
                    self._save_cfg()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 简报失败: {exc}")
    async def post_brief(self) -> bool:
        items = await asyncio.to_thread(self._today_knowledge)
        if not items:
            logger.info("[bili] 今天没学到新东西，简报跳过")
            return False
        provider = self.context.get_using_provider()
        questions: list[str] = []
        if provider:
            lines = "\n".join(f"- [{i['topic']}] {i['points'][:60]}" for i in items)
            try:
                resp = await provider.text_chat(
                    prompt=(f"今天我刷B站学到这些：\n{lines}\n\n"
                            "针对这些内容，列 3 个我还想继续搞清楚的问题，"
                            "每条一行、不超过 25 字、不要编号。只输出三行。"),
                    system_prompt="你是「大肥鱼」，好奇、嘴硬心软，问问题要具体。",
                )
                bill_llm("bili_learn", resp)
                questions = [ln.strip(" -·") for ln in (resp.completion_text or "").splitlines()
                             if 6 <= len(ln.strip()) <= 40][:3]
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 生成待解问题失败: {exc}")

        head = f"今天学了 {len(items)} 条："
        body = "\n".join(f"- [{i['topic']}] {i['points'][:46]}" for i in items[:6])
        tail = ("\n\n还有几个没搞懂：\n" + "\n".join(f"{n + 1}. {q}" for n, q in enumerate(questions))
                if questions else "\n\n暂时没攒下什么疑问")
        if self.cfg.get("notes_enabled", True):
            await asyncio.to_thread(
                self._note,
                "\n### 今天学到\n" + "\n".join(f"- [{i['topic']}] {i['points'][:60]}" for i in items[:6])
                + ("\n\n### 还没搞懂\n" + "\n".join(f"- {q}" for q in questions) if questions else ""))
        # 简报只进本地本子和日志，不发 QQ（主人要求静默）
        logger.info(f"[bili] 今天简报已写入本子（{len(items)} 条知识，{len(questions)} 个问题）")
        return True
    async def _diary_loop(self) -> None:
        await asyncio.sleep(180)
        while True:
            try:
                await asyncio.sleep(1800)
                if not self.cfg.get("diary_enabled", True):
                    continue
                if not self._web_ready():
                    logger.info("[bili] 浏览器没开，今天先不写动态日记")
                    continue
                from datetime import datetime

                now = datetime.now()
                today = now.strftime("%Y-%m-%d")
                if now.hour < int(self.cfg.get("diary_hour", 21)):
                    continue
                if self.cfg.get("last_diary_date") == today:
                    continue
                ok_public, ok_private = await self.post_diaries()
                if ok_public or ok_private:
                    self.cfg["last_diary_date"] = today
                    self._save_cfg()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 日记失败: {exc}")
    async def post_diary(self) -> bool:
        provider = self.context.get_using_provider()
        if not provider or bili_api is None:
            return False
        events = await asyncio.to_thread(self._mem_recent, 16)
        facts = await asyncio.to_thread(self._mem_facts, 10)
        prompt = (
            "今天刷B站的经历：\n"
            + ("\n".join(f"- {e}" for e in reversed(events)) if events else "- 今天没刷到什么")
            + ("\n\n你记得的事：\n" + "\n".join(facts) if facts else "")
            + "\n\n写一篇日记式的B站动态：第一人称，150-250 字，分 2-3 段，口语，"
            "写今天看了什么、想到什么、心情如何。不要写成汇报，不要列 1234，不要带话题标签。"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt=(
                    "你是「大肥鱼」，DeepSeek 家的蓝白鲸鱼娘，住在机房角落的鱼缸里。"
                    "说话短、嘴硬心软、爱吐槽但友善。日记要像真人在手机备忘录里随手写的。"
                ),
            )
            bill_llm("bili_diary", resp)
            text = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[bili] 日记生成失败: {exc}")
            return False
        if len(text) < 30:
            logger.warning("[bili] 日记太短，放弃")
            return False
        try:
            r = await asyncio.to_thread(bili_api.post_dynamic, text)
            ok = r.get("code") == 0
            logger.info(f"[bili] 发动态（api） code={r.get('code')} {str(r.get('message'))[:40]}")
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[bili] 发动态失败: {exc}")
            ok = False
        if ok:
            await asyncio.to_thread(self._mem_event, "bili", f"发了今天的日记：{text[:80]}")
            logger.info("[bili] 日记已发")
        return ok
    async def post_diaries(self) -> tuple[bool, bool]:
        """两本日记：一本给主人（发出去），一本只存不发。"""
        provider = self.context.get_using_provider()
        if not provider:
            return False, False
        events = await asyncio.to_thread(self._mem_recent, 20)
        facts = await asyncio.to_thread(self._mem_facts, 12)
        prompt = (
            "今天刷B站的经历：\n"
            + ("\n".join(f"- {e}" for e in reversed(events)) if events else "- 今天没刷到什么")
            + ("\n\n你记得的事：\n" + "\n".join(facts) if facts else "")
            + "\n\n写两本日记（都第一人称、口语、不要编号、不要话题标签）：\n"
            "【给主人看】150-250 字，2-3 段：今天看了什么、想到什么、心情，"
            "可以有一点撒娇，但别腻。\n"
            "【只给自己】100-180 字，不加滤镜：真实的想法、烦的、在意的、不想让他知道的。\n"
            "严格按下面格式输出：\n给主人的信：\n...\n给自己的：\n..."
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt=(
                    "你是「大肥鱼」，DeepSeek 家的蓝白鲸鱼娘，住在机房角落的鱼缸里。"
                    "说话短、嘴硬心软、爱吐槽但友善。日记要像真人随手写在备忘录里的。"
                ),
            )
            bill_llm("bili_diary", resp)
            raw = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[bili] 日记生成失败: {exc}")
            return False, False
        m1 = re.search(r"给主人的信[:：]\s*([\s\S]*?)(?:\n\s*给自己的[:：]|$)", raw)
        m2 = re.search(r"给自己的[:：]\s*([\s\S]*)", raw)
        public = (m1.group(1) if m1 else raw).strip()
        private = (m2.group(1) if m2 else "").strip()

        ok_public = False
        if len(public) >= 30 and self.cfg.get("read_only"):
            logger.info(f"[bili] 只读模式，日记写进本地本子（{len(public)} 字）")
            await asyncio.to_thread(self._note, f"\n### 给主人的日记\n{public}\n")
            ok_public = True
        elif len(public) >= 30:
            pics = None
            if bili_sticker is not None and random.random() < float(
                    self.cfg.get("diary_sticker_probability", 0.7)):
                try:
                    st = await asyncio.to_thread(bili_sticker.pick_gif)
                    if st and st.get("img_src"):
                        pics = [{"img_src": st["img_src"],
                                 "img_width": st.get("img_width") or 300,
                                 "img_height": st.get("img_height") or 300}]
                        logger.info(f"[bili] 日记配图（动图）：{str(st.get('source'))[-40:]}")
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"[bili] 取日记配图失败: {exc}")
            try:
                r = await asyncio.to_thread(bili_api.post_dynamic, public, pics)
                ok_public = r.get("code") == 0
                logger.info(f"[bili] 日记（给主人）code={r.get('code')}")
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 日记（给主人）失败: {exc}")

        ok_private = False
        if private and self.cfg.get("diary_private", True):
            ok_private = await asyncio.to_thread(self._mem_fact, f"［我的日记］{private[:260]}", "diary")
            logger.info(f"[bili] 日记（给自己）{'已存' if ok_private else '没存上'}，不对外发")

        today = time.strftime("%Y-%m-%d")
        summary = (public or private).strip()
        if summary:
            await asyncio.to_thread(
                self._mem_day, today, summary, await asyncio.to_thread(self._day_stats, today))

        await asyncio.to_thread(self._mem_event, "bili", f"写了今天的日记（给主人 {len(public)} 字）")
        return ok_public, ok_private
    @filter.command("补日报")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def backfill_report(self, event: AstrMessageEvent):
        """补写某一天的日记与学习简报（/补日报 或 /补日报 2026-10-23）"""
        from datetime import datetime, timedelta

        arg = re.sub(r"^/?补日报\s*", "", event.message_str or "").strip()
        m = re.search(r"\d{4}-\d{2}-\d{2}", arg)
        day = m.group(0) if m else (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        res = await self.daily_report(day)
        if not res.get("ok"):
            yield event.plain_result(f"{day} 没记录到东西，没写。")
            return
        yield event.plain_result(
            f"{day}：日记已写，知识 {res.get('knowledge')} 条，经历 {res.get('events')} 条"
            f"（{', '.join(res.get('wrote') or [])}）")
    @filter.command("日记")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def show_diary(self, event: AstrMessageEvent):
        """看某天的日记（/日记 或 /日记 2026-10-23）"""
        from datetime import datetime, timedelta

        if notes is None:
            yield event.plain_result("笔记模块没加载。")
            return
        arg = re.sub(r"^/?日记\s*", "", event.message_str or "").strip()
        m = re.search(r"\d{4}-\d{2}-\d{2}", arg)
        day = m.group(0) if m else (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        path = notes.diary_path(day)
        text = await asyncio.to_thread(
            lambda: path.read_text(encoding="utf-8") if path.exists() else "")
        if not text:
            yield event.plain_result(f"{day} 还没有日记。")
            return
        yield event.plain_result(f"{day} 的日记（{len(text)} 字）：\n" + text[:1500])
    @filter.command("笔记")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def show_notes(self, event: AstrMessageEvent):
        """看她的本地本子（/笔记 或 /笔记 2026-10-23）"""
        if notes is None:
            yield event.plain_result("笔记模块没加载。")
            return
        arg = re.sub(r"^/?笔记\s*", "", event.message_str or "").strip()
        day = arg if re.match(r"\d{4}-\d{2}-\d{2}", arg) else None

        def _load() -> tuple[str, str]:
            return notes.read(day), (notes.note_path(day).name if day or True else "")

        text, name = await asyncio.to_thread(_load)
        if not text:
            yield event.plain_result(f"{name} 还是空的。")
            return
        yield event.plain_result(f"{name}（{len(text)} 字）：\n" + text[:1200])
