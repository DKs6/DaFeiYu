"""BiliWatcher 的写入层（WriteMixin）：风控判定、限速配额、评论长度、发评论。

这一层是「安全养鱼」的落点：只读冻结、风控冷却、每日配额、八股复检都在这里。
改动它之前先读一遍 README 的「当前状态：只读」一节。

这个文件不会被 import，而是由 bili_plugin.py 用 exec 执行进同一命名空间。
方法体逐字从原 bili_plugin.py 搬来，未改逻辑。
"""
from __future__ import annotations


class WriteMixin:
    def _web_ready(self) -> bool:
        if bili_web is None or bili_api is None:
            return False
        try:
            return bili_web.cdp_alive()
        except Exception:  # noqa: BLE001
            return False
    def _writes_frozen(self) -> bool:
        """账号安全期：即使 read_only 被关掉，也不许写 B站。"""
        until = float(self.cfg.get("write_frozen_until") or 0)
        return time.time() < until
    def _note_risk(self, where: str, code: int | None, msg: str = "") -> bool:
        """撞风控就停下来休息，别把账号往死里用。"""
        if code in self.RISK_CODES:
            self._risk_until = time.time() + 2 * 3600
            self._session_active = False
            logger.warning(f"[bili] 触发风控（{where} code={code} {msg[:40]}），暂停 2 小时")
            nudge_mood(-4, {"担心": 4, "难过": 2}, f"刷B站被拦了（{where}）")
            return True
        return False
    def _web_prepare(self, bvid: str, like: bool, collect: bool) -> list[str]:
        """让浏览器真的打开这个视频，然后按口味点赞/收藏（都走接口）。"""
        try:
            bili_web.navigate(f"https://www.bilibili.com/video/{bvid}")
            time.sleep(3)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 浏览器打开视频失败: {exc}")
        if self.cfg.get("read_only") or self._writes_frozen():
            like = collect = False
        if like:
            try:
                r = bili_api.like(bvid)
                if not self._note_risk("点赞", r.get("code"), str(r.get("message"))):
                    logger.info(f"[bili] 已点赞（api） code={r.get('code')}")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 点赞失败: {exc}")
        if collect:
            try:
                r = bili_api.fav(bvid)
                if not self._note_risk("收藏", r.get("code"), str(r.get("message"))):
                    logger.info(f"[bili] 已收藏（api） code={r.get('code')}")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 收藏失败: {exc}")
        return []
    def _recent_comment_openings(self, limit: int = 5) -> list[str]:
        """她最近几条评论的开头——用来防止"每次都一个套路"。"""
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return []
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT text FROM events WHERE kind='bili' AND text LIKE '%留了评论：%'"
                    " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        except Exception:  # noqa: BLE001
            return []
        heads = []
        for (text,) in rows:
            body = text.split("留了评论：", 1)[-1]
            heads.append(bili_style.opening(body, 6) if bili_style else body[:6])
        return heads
    def _enforce_length(self, text: str, limit: int) -> str:
        """硬截断：超过 limit 就在最后一个句读处断开，砍到一句话为止。"""
        text = (text or "").strip()
        if len(text) <= limit:
            return text
        cut = text[:limit]
        for i in range(len(cut) - 1, max(4, limit // 2), -1):
            if cut[i] in "。！？，、；…!?,;":
                return cut[:i].rstrip("，、；…,; ")
        return cut.rstrip()
    def _pick_sticker(self) -> list[dict] | None:
        """按概率挑一张大肥鱼二创表情（gif 已抽成静态图，B站评论区不让发动图）。"""
        if bili_sticker is None:
            return None
        if random.random() >= float(self.cfg.get("sticker_probability", 0.35)):
            return None
        try:
            st = bili_sticker.pick()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 取表情失败: {exc}")
            return None
        if not st:
            return None
        logger.info(f"[bili] 带表情：{st.get('source', '')[-40:]}")
        return [{"img_src": st["img_src"],
                 "img_width": st.get("img_width") or 480,
                 "img_height": st.get("img_height") or 480}]
    def _comment_quota_ok(self) -> tuple[bool, str]:
        """评论限流：两次至少隔 N 分钟，一天最多 M 条。"""
        now = time.time()
        today = time.strftime("%Y-%m-%d")
        if self.cfg.get("comment_count_date") != today:
            self.cfg["comment_count_date"] = today
            self.cfg["comment_count"] = 0
            self._save_cfg()
        gap_min = int(self.cfg.get("comment_min_gap_minutes", 90))
        last = float(self.cfg.get("last_comment_ts") or 0)
        if gap_min and now - last < gap_min * 60:
            left = int(gap_min - (now - last) / 60)
            return False, f"距上条评论还不到 {gap_min} 分钟（还剩 {left} 分钟）"
        limit = int(self.cfg.get("comment_max_per_day", 3))
        used = int(self.cfg.get("comment_count") or 0)
        if limit and used >= limit:
            return False, f"今天已经评论 {used} 条（上限 {limit}）"
        return True, ""
    def _web_comment(self, bvid: str, text: str) -> bool:
        # 只读模式 / 账号安全冻结：不写公开评论，只留草稿
        if self.cfg.get("read_only") or self._writes_frozen():
            self._save_draft(text, bvid)
            logger.info(f"[bili] 不写评论（只读或冻结中），草稿：{text[:60]}")
            return False

        # 账号守卫：浏览器登录的必须是「大肥鱼」，否则会把评论发到主人账号名下
        if bili_api is not None:
            ok_acct, why = bili_api.write_allowed()
            if not ok_acct:
                self._save_draft(text, bvid)
                logger.warning(f"[bili] 不发评论：{why}（已存草稿）")
                return False

        ok_quota, why_not = self._comment_quota_ok()
        if not ok_quota:
            self._save_draft(text, bvid)
            logger.info(f"[bili] 限流：{why_not}，存草稿")
            return False

        # 优先走"浏览器里手打"——人类路径，风控风险最低
        if self.cfg.get("comment_via_ui", True) and bili_web is not None and self._web_ready():
            try:
                if not bili_web.is_video_page():
                    bili_web.navigate(f"https://www.bilibili.com/video/{bvid}")
                    time.sleep(6)
                ok, why = bili_web.comment_via_ui(text)
                if ok:
                    logger.info(f"[bili] 发评论（界面手打）成功：{text[:40]}")
                    self.cfg["last_comment_ts"] = time.time()
                    self.cfg["comment_count"] = int(self.cfg.get("comment_count") or 0) + 1
                    self._save_cfg()
                    return True
                logger.warning(f"[bili] 界面手打没成：{why}")
                if not self.cfg.get("api_fallback", False):
                    self._save_draft(text, bvid)
                    return False
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 界面发评论异常: {exc}")
                if not self.cfg.get("api_fallback", False):
                    self._save_draft(text, bvid)
                    return False

        try:
            pics = self._pick_sticker()
            r = bili_api.comment(bvid, text, pictures=pics)
            code = r.get("code")
            if self._note_risk("评论", code, str(r.get("message"))):
                return False
            ok = code == 0
            logger.info(f"[bili] 发评论（api） code={code} msg={str(r.get('message'))[:40]}"
                        + ("（带图）" if pics else ""))
            if ok:
                self.cfg["last_comment_ts"] = time.time()
                self.cfg["comment_count"] = int(self.cfg.get("comment_count") or 0) + 1
                self._save_cfg()
            return ok
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[bili] 发评论失败: {exc}")
            return False
