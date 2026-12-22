"""BiliWatcher 的命令层（CommandMixin）：所有 /命令 与给模型用的工具。

这些方法带 @filter.command / @filter.llm_tool 装饰器，装饰器在类创建时就注册到
AstrBot 的 handler 表里 —— 所以它们和类必须在同一个命名空间执行（见 bili_plugin.py 顶部）。

方法体逐字从原 bili_plugin.py 搬来，未改逻辑。
"""
from __future__ import annotations


class CommandMixin:
    @filter.command("刷b站")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual(self, event: AstrMessageEvent):
        """开始刷B站（会一直刷到你说停）"""
        self._load_cfg()
        started = await self.start_session(event.unified_msg_origin)
        yield event.plain_result((await self._ack_line_live()) if started else "已经在刷了")
    @filter.command("关键词")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def keyword_cmd(self, event: AstrMessageEvent):
        """关键词模式：/关键词 开 | 关 | 添加 xx | 删除 xx | 设置 a,b,c"""
        self._load_cfg()
        arg = re.sub(r"^/?关键词\s*", "", event.message_str or "").strip()
        words = [k for k in (self.cfg.get("keywords") or []) if str(k).strip()]
        if not arg or arg in ("状态", "查看"):
            state = "开" if self._keyword_mode() else "关"
            yield event.plain_result(
                f"关键词模式：{state}\n关键词：{'、'.join(words) or '（空）'}\n"
                "用法：/关键词 开｜关｜添加 xx｜删除 xx｜设置 a,b,c")
            return
        if arg in ("开", "打开", "启用"):
            if not words:
                yield event.plain_result("还没有关键词，先 /关键词 添加 大肥鱼")
                return
            self.cfg["keyword_mode"] = True
            self._save_cfg()
            yield event.plain_result(f"关键词模式开了，只刷：{'、'.join(words)}")
            return
        if arg in ("关", "关闭", "停用"):
            self.cfg["keyword_mode"] = False
            self._save_cfg()
            yield event.plain_result("关键词模式关了，回去刷推荐流。")
            return
        if arg.startswith("添加"):
            word = re.sub(r"^添加\s*", "", arg).strip()
            if word and word not in words:
                words.append(word)
                self.cfg["keywords"] = words[:12]
                self._save_cfg()
            yield event.plain_result(f"关键词：{'、'.join(words)}")
            return
        if arg.startswith("删除"):
            word = re.sub(r"^删除\s*", "", arg).strip()
            words = [w for w in words if w != word]
            self.cfg["keywords"] = words
            self._save_cfg()
            yield event.plain_result(f"关键词：{'、'.join(words) or '（空）'}")
            return
        if arg.startswith("设置"):
            raw = re.sub(r"^设置\s*", "", arg)
            words = [w.strip() for w in re.split(r"[,，、]", raw) if w.strip()]
            self.cfg["keywords"] = words[:12]
            self._save_cfg()
            yield event.plain_result(f"关键词：{'、'.join(words) or '（空）'}")
            return
        yield event.plain_result("用法：/关键词 开｜关｜添加 xx｜删除 xx｜设置 a,b,c")
    @filter.command("发现流")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def discover_cmd(self, event: AstrMessageEvent):
        """多源发现：/发现流 [开|关|概率 0.5|搜索 0.2|关键词 查看|添加 x|删除 x|设置 a,b|清空题材]"""
        self._load_cfg()
        arg = re.sub(r"^/?发现流\s*", "", event.message_str or "").strip()
        p_discover = float(self.cfg.get("discover_probability", 0.45))
        p_search = float(self.cfg.get("discover_search_probability", 0.2))
        if not arg or arg in ("状态", "查看"):
            topics = [t for t in (self.cfg.get("recent_topics") or []) if t]
            words = [k for k in (self.cfg.get("discovery_keywords") or []) if str(k).strip()]
            pool = words or getattr(type(self), "DISCOVER_KEYWORDS", [])
            yield event.plain_result(
                f"发现流：{'开' if self.cfg.get('discover_enabled', True) else '关'}"
                f"（概率 {p_discover:.0%}）\n"
                f"主题搜索：{'开' if self.cfg.get('discover_search_enabled', True) else '关'}"
                f"（概率 {p_search:.0%}）\n"
                f"来源：热门 / 分区排行 / 入站必刷 / 相关推荐 / 主题搜索\n"
                f"关键词池：{len(pool)} 个｜最近题材：{'、'.join(topics[-5:]) or '（无）'}\n"
                "用法：/发现流 开｜关｜概率 0.5｜搜索 0.2｜关键词 查看｜清空题材")
            return
        if arg in ("开", "打开", "启用"):
            self.cfg["discover_enabled"] = True
            self.cfg["discover_search_enabled"] = True
            self._save_cfg()
            yield event.plain_result("多源发现开了：热门 / 分区排行 / 入站必刷 / 相关推荐 / 主题搜索。")
            return
        if arg in ("关", "关闭", "停用"):
            self.cfg["discover_enabled"] = False
            self.cfg["discover_search_enabled"] = False
            self._save_cfg()
            yield event.plain_result("多源发现关了，回到推荐流。")
            return
        if arg.startswith("概率"):
            try:
                val = float(re.sub(r"^概率\s*", "", arg))
            except ValueError:
                val = -1
            if 0 <= val <= 1:
                self.cfg["discover_probability"] = val
                self._save_cfg()
                yield event.plain_result(f"发现流概率设为 {val:.0%}。")
            else:
                yield event.plain_result("概率要在 0 到 1 之间，比如 /发现流 概率 0.6")
            return
        if arg.startswith("搜索"):
            try:
                val = float(re.sub(r"^搜索\s*", "", arg))
            except ValueError:
                val = -1
            if 0 <= val <= 1:
                self.cfg["discover_search_probability"] = val
                self._save_cfg()
                yield event.plain_result(f"主题搜索概率设为 {val:.0%}。")
            else:
                yield event.plain_result("概率要在 0 到 1 之间，比如 /发现流 搜索 0.3")
            return
        if arg.startswith("关键词"):
            sub = re.sub(r"^关键词\s*", "", arg).strip()
            words = [k for k in (self.cfg.get("discovery_keywords") or []) if str(k).strip()]
            if not words:
                words = list(getattr(type(self), "DISCOVER_KEYWORDS", []))
            if sub in ("", "查看", "状态"):
                yield event.plain_result(f"发现关键词（{len(words)}）：{'、'.join(words)}")
                return
            if sub.startswith("添加"):
                word = re.sub(r"^添加\s*", "", sub).strip()
                if word and word not in words:
                    words.append(word)
                self.cfg["discovery_keywords"] = words[:60]
                self._save_cfg()
                yield event.plain_result(f"已加：{word}（共 {len(words)} 个）")
                return
            if sub.startswith("删除"):
                word = re.sub(r"^删除\s*", "", sub).strip()
                words = [w for w in words if w != word]
                self.cfg["discovery_keywords"] = words
                self._save_cfg()
                yield event.plain_result(f"已删：{word}（剩 {len(words)} 个）")
                return
            if sub.startswith("设置"):
                raw = re.sub(r"^设置\s*", "", sub)
                words = [w.strip() for w in re.split(r"[,，、]", raw) if w.strip()]
                self.cfg["discovery_keywords"] = words[:60]
                self._save_cfg()
                yield event.plain_result(f"关键词池设为 {len(words)} 个：{'、'.join(words[:10])}…")
                return
            yield event.plain_result("用法：/发现流 关键词 查看｜添加 x｜删除 x｜设置 a,b")
            return
        if arg in ("清空题材", "清空"):
            self.cfg["recent_topics"] = []
            self._save_cfg()
            yield event.plain_result("最近题材记录清空了。")
            return
        yield event.plain_result(
            "用法：/发现流 开｜关｜概率 0.5｜搜索 0.2｜关键词 查看｜清空题材")
    @filter.command("收藏")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def owner_fav_cmd(self, event: AstrMessageEvent):
        """主人的收藏：/收藏 开 | 关 | 列表"""
        self._load_cfg()
        arg = re.sub(r"^/?收藏\s*", "", event.message_str or "").strip()
        if arg in ("开", "打开", "同意"):
            self.cfg["owner_fav_enabled"] = True
            self.cfg["owner_fav_requested"] = False
            self._save_cfg()
            yield event.plain_result("好，她可以看你收藏过的视频了（只读）。")
            return
        if arg in ("关", "关闭", "不同意"):
            self.cfg["owner_fav_enabled"] = False
            self.cfg["owner_fav_requested"] = False
            self._save_cfg()
            yield event.plain_result("关了，她看不到你的收藏。")
            return
        if not self.cfg.get("owner_fav_enabled"):
            req = "她申请过，等你答复。" if self.cfg.get("owner_fav_requested") else ""
            yield event.plain_result(
                f"现在没开。{req}\n开了之后她才能读你收藏过的视频（只读，不会动你的收藏夹）。\n"
                "用法：/收藏 开｜关｜列表")
            return
        items = await asyncio.to_thread(self._owner_favs, 10)
        if not items:
            yield event.plain_result("没读到收藏（可能是私密收藏夹，或登录态失效）。")
            return
        body = "\n".join(f"{i + 1}. {v['title'][:40]}（{v['owner'][:12]}）"
                         for i, v in enumerate(items))
        yield event.plain_result(f"你最近收藏的 {len(items)} 个视频：\n{body}")
    @filter.command("同意收藏")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def approve_owner_fav(self, event: AstrMessageEvent):
        """同意她提出的「看看你的收藏」申请"""
        self._load_cfg()
        self.cfg["owner_fav_enabled"] = True
        self.cfg["owner_fav_requested"] = False
        self._save_cfg()
        yield event.plain_result("同意了。她现在能看你收藏过的视频了。")
    @filter.command("驳回收藏")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def reject_owner_fav(self, event: AstrMessageEvent):
        """驳回申请"""
        self._load_cfg()
        self.cfg["owner_fav_requested"] = False
        self._save_cfg()
        yield event.plain_result("好，没同意。")
    @filter.llm_tool(name="request_owner_favs")
    async def request_owner_favs(self, event: AstrMessageEvent):
        """申请看看主人收藏过的视频（用来更了解他喜欢什么）。主人同意后你才能读。"""
        self._load_cfg()
        if self.cfg.get("owner_fav_enabled"):
            return "主人已经同意了，你可以直接用 see_owner_favs 看"
        if self.cfg.get("owner_fav_requested"):
            return "已经申请过了，等主人回复"
        self.cfg["owner_fav_requested"] = True
        self._save_cfg()
        try:
            from astrbot.api.event import MessageChain
            from astrbot.api.message_components import Plain

            await self.context.send_message(
                event.unified_msg_origin,
                MessageChain([Plain("主人，我想看看你收藏过的视频，可以吗？"
                                    "同意就回 /同意收藏，不想就回 /驳回收藏。")]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 发送收藏申请失败: {exc}")
        return "已经发消息问主人了"
    @filter.llm_tool(name="see_owner_favs")
    async def see_owner_favs(self, event: AstrMessageEvent, limit: str = "8"):
        """看看主人收藏过哪些视频（主人同意后才能用）。用来了解他的口味。

        Args:
            limit(string): 看几条，默认 8
        """
        self._load_cfg()
        if not self.cfg.get("owner_fav_enabled"):
            return "主人还没同意，先用 request_owner_favs 申请"
        try:
            n = max(1, min(int(str(limit or "8")), 1000))
        except ValueError:
            n = 8
        items = await asyncio.to_thread(self._owner_favs, n)
        if not items:
            return "没读到收藏（可能是私密收藏夹，或登录态失效）"
        await asyncio.to_thread(
            self._mem_event, "bili", f"翻了主人的收藏，看到：{items[0]['title'][:40]} 等 {len(items)} 个")
        show = items[:200]
        lines = [f"{i + 1}. {v['title'][:50]}（{v['owner'][:14]}）"
                 for i, v in enumerate(show)]
        head = f"主人收藏里最近的这些（一共 {len(items)} 个）："
        if len(items) > len(show):
            head += f"\n先列前 {len(show)} 个，剩下 {len(items) - len(show)} 个没展开"
        return head + "\n" + "\n".join(lines)
    @filter.command("冻结")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def freeze_writes(self, event: AstrMessageEvent):
        """账号安全期：彻底禁止写 B站（/冻结 7 天）"""
        m = re.search(r"(\d+)", event.message_str or "")
        days = int(m.group(1)) if m else 7
        self.cfg["write_frozen_until"] = time.time() + days * 86400
        self.cfg["read_only"] = True
        self._save_cfg()
        yield event.plain_result(f"已冻结 {days} 天：不评论、不点赞、不发动态。")
    @filter.command("解冻")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def unfreeze_writes(self, event: AstrMessageEvent):
        """解除冻结（解冻后仍受 read_only 控制）"""
        self.cfg["write_frozen_until"] = 0
        self._save_cfg()
        yield event.plain_result(
            "冻结解除了。" + ("但 read_only 还开着，仍然不写。" if self.cfg.get("read_only") else ""))
    @filter.command("清草稿")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def clear_drafts(self, event: AstrMessageEvent):
        """清空只读模式攒下的草稿"""
        import sqlite3

        db = self._mem_db()

        def _clear() -> int:
            if not db.exists():
                return 0
            with sqlite3.connect(db, timeout=10) as conn:
                cur = conn.execute("DELETE FROM drafts")
                return cur.rowcount

        n = await asyncio.to_thread(_clear)
        yield event.plain_result(f"清掉了 {n} 条草稿。")
    @filter.command("草稿")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def show_drafts(self, event: AstrMessageEvent):
        """只读模式下她本来想发的评论（/草稿）"""
        import sqlite3

        db = self._mem_db()

        def _load() -> list[tuple]:
            if not db.exists():
                return []
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS drafts (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " ts REAL NOT NULL, bvid TEXT NOT NULL DEFAULT '', text TEXT NOT NULL,"
                    " hits TEXT NOT NULL DEFAULT '')")
                return conn.execute(
                    "SELECT id, ts, text, hits FROM drafts ORDER BY id DESC LIMIT 8").fetchall()

        rows = await asyncio.to_thread(_load)
        if not rows:
            yield event.plain_result("还没有草稿（只读模式下每刷一条都会留一条）。")
            return
        lines = []
        for kid, ts, text, hits in rows:
            at = time.strftime("%m-%d %H:%M", time.localtime(ts))
            flag = f" ⚠{hits}" if hits else ""
            lines.append(f"#{kid} {at}{flag}\n  {text[:90]}")
        yield event.plain_result("最近的草稿：\n" + "\n".join(lines))
    @filter.command("刷b站状态")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_status(self, event: AstrMessageEvent):
        """看看她现在的刷B站状态"""
        self._load_cfg()
        backend = "网页版（Edge）" if self._web_ready() else "浏览器没开"
        state = "正在刷" if self._session_active else "没在刷"
        prefs = await asyncio.to_thread(self._taste_profile)
        seen = self.cfg.get("seen") or {}
        topics = [t for t in (self.cfg.get("recent_topics") or []) if t][-5:]
        discover = ("开" if self.cfg.get("discover_enabled", True) else "关")
        yield event.plain_result(
            f"状态：{state}\n后端：{backend}\n"
            f"关键词：{'、'.join(self.cfg.get('keywords') or []) or '（空）'}\n"
            f"最近刷过 {len(seen)} 个（7 天内不重复）\n"
            f"发现流：{discover}（{float(self.cfg.get('discover_probability', 0.45)):.0%}）"
            f"｜推荐流 {float(self.cfg.get('feed_probability', 0.3)):.0%}\n"
            f"最近题材：{'、'.join(topics) or '（无）'}\n"
            f"口味：{prefs[:120]}"
        )
    @filter.command("停止刷b站")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_stop(self, event: AstrMessageEvent):
        """叫她停下来"""
        stopped = self.stop_session()
        yield event.plain_result(random.choice(self.STOP_ACKS) if stopped else "本来就没在刷")
    @filter.command("写日记")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_diary(self, event: AstrMessageEvent):
        """立刻写今天的日记（给主人的发动态，给自己的只存）"""
        self._load_cfg()
        ok_public, ok_private = await self.post_diaries()
        if ok_public or ok_private:
            self.cfg["last_diary_date"] = time.strftime("%Y-%m-%d")
            self._save_cfg()
        msg = ("日记写好了" if ok_public else "动态没发出去") + ("，私密那本也写了" if ok_private else "")
        yield event.plain_result(msg)
    @filter.command("查回复")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_replies(self, event: AstrMessageEvent):
        """立刻检查一下有没有人回她"""
        n = await self.check_replies()
        yield event.plain_result(f"处理了 {n} 条。" if n else "没有新回复。")
    @filter.command("待审")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_pending(self, event: AstrMessageEvent):
        """看看有哪些草稿等你批"""
        items = await asyncio.to_thread(self._list_pending)
        if not items:
            yield event.plain_result("没有待审的草稿。")
            return
        lines = [f"#{i['id']} → {i['payload'].get('user')}「{i['payload'].get('quote','')[:20]}」"
                 f" 我想回：{i['text'][:40]}" for i in items[:8]]
        yield event.plain_result("\n".join(lines) + "\n\n/批准 <编号> 发送，/驳回 <编号> 丢掉")
    @filter.command("批准")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_approve(self, event: AstrMessageEvent):
        """发送某条待审草稿"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用 /批准 3 这样指定编号")
            return
        pid = int(m.group(1))
        items = [i for i in await asyncio.to_thread(self._list_pending) if i["id"] == pid]
        if not items:
            yield event.plain_result("没有这个编号的草稿。")
            return
        it = items[0]
        p = it["payload"]
        root = int(p.get("root") or 0) or None
        parent = int(p.get("parent") or 0) or None
        if p.get("bvid"):
            r = await asyncio.to_thread(bili_api.comment, p["bvid"], it["text"], root, parent)
        else:
            r = await asyncio.to_thread(bili_api.comment_opus, p.get("opus"), it["text"], root, parent)
        ok = r.get("code") == 0
        if ok:
            await asyncio.to_thread(self._set_pending, pid, "sent")
            await asyncio.to_thread(self._mem_event, "bili", f"（审批后）回复了{p.get('user')}：{it['text'][:60]}")
        yield event.plain_result("发出去了。" if ok else f"没发成：{r.get('message')}")
    @filter.command("驳回")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual_reject(self, event: AstrMessageEvent):
        """丢掉某条待审草稿"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用 /驳回 3 这样指定编号")
            return
        ok = await asyncio.to_thread(self._set_pending, int(m.group(1)), "rejected")
        yield event.plain_result("丢掉了。" if ok else "没有这个编号的草稿。")
    @filter.llm_tool(name="browse_bilibili")
    async def browse_tool(self, event: AstrMessageEvent, reason: str = ""):
        """开始刷B站：会一直看视频、点赞、收藏、评论、回复别人，直到用户说停。

        当用户让你"去刷B站/看看B站/刷会儿B站/逛逛B站/找点视频看"时调用。

        Args:
            reason(string): 为什么现在想刷，可不填
        """
        started = await self.start_session(event.unified_msg_origin)
        # 返回给模型自己组织一句话，不要再从固定句池里挑
        return ("已经开始了，后台在刷" if started else "已经在刷了，不用重复开")
