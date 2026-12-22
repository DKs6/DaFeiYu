"""BiliWatcher 的选片层（FeedMixin）：推荐流 / 关键词 / 收藏，加偏好与评分。

这个文件不会被 import，而是由 bili_plugin.py 用 exec 执行进同一命名空间 ——
AstrBot 按 handler.__module__ 绑定插件，类必须定义在入口模块里。

方法体逐字从原 bili_plugin.py 搬来，未改逻辑。
"""
from __future__ import annotations


class FeedMixin:
    @staticmethod
    def _get(url: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)
    def _search_videos(self, keyword: str) -> list[dict]:
        """按关键词搜视频。

        优先用浏览器搜（B站搜索接口现在要 WBI 签名，直连会 412），
        浏览器没开才退回接口。
        """
        if self._web_ready() and bili_search_web is not None:
            try:
                found = bili_search_web.search(keyword, 12)
                out = []
                for it in found:
                    bvid = it.get("bvid") or ""
                    if not bvid:
                        continue
                    out.append({
                        "bvid": bvid,
                        "title": it.get("title") or "",
                        "owner": {"name": ""},
                        "desc": "",
                        "aid": 0,
                        "pubdate": 0,
                    })
                if out:
                    logger.info(f"[bili] 浏览器搜索「{keyword}」拿到 {len(out)} 条")
                    return out
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 浏览器搜索失败: {exc}")

        url = ("https://api.bilibili.com/x/web-interface/search/type"
               f"?search_type=video&order=pubdate&keyword={urllib.parse.quote(keyword)}")
        data = self._get(url)
        raw = (data.get("data") or {}).get("result") or []
        min_year = int(self.cfg.get("min_pubdate_year", 2026))
        cutoff = datetime.date(min_year, 1, 1).timetuple()
        min_ts = time.mktime(cutoff)
        out = []
        for item in raw:
            ts = item.get("pubdate") or item.get("senddate") or 0
            if int(self.cfg.get("min_pubdate_year", 2026)) and ts and ts < min_ts:
                continue
            title = re.sub(r"<[^>]+>", "", item.get("title", ""))
            out.append({
                "bvid": item.get("bvid", ""),
                "title": title,
                "owner": {"name": item.get("author", "")},
                "desc": re.sub(r"<[^>]+>", "", item.get("description", "") or ""),
                "aid": item.get("aid") or 0,
                "pubdate": ts,
            })
        out.sort(key=lambda v: v.get("pubdate") or 0, reverse=True)
        return [v for v in out if v["bvid"]]
    # ------------------------------------------------------------ 多源发现
    # 推荐流是“按账号画像”推的，题材会越刷越窄；这里用公共接口
    # （热门 / 分区排行 / 入站必刷 / 相关推荐 / 主题搜索）扩宽来源。
    RANK_RIDS = {
        "动画": 1, "番剧": 13, "国创": 167, "音乐": 3, "舞蹈": 129, "游戏": 4,
        "科技": 36, "数码": 188, "生活": 160, "美食": 211, "动物": 217,
        "影视": 181, "电影": 23, "电视剧": 11, "纪录片": 177, "搞笑": 138,
        "鬼畜": 119, "时尚": 155, "汽车": 223, "运动": 234, "资讯": 202,
    }
    DISCOVER_KEYWORDS = [
        "纪录片", "科普", "历史", "电影解说", "摄影", "手工", "木工", "魔术",
        "天文", "数学", "心理学", "建筑", "编程", "人工智能", "机械", "化学",
        "美食探店", "旅行", "健身", "乐器", "live 现场", "评测", "开箱",
        "冷知识", "演讲", "访谈", "动画短片", "独立游戏", "开源项目", "考古",
    ]

    @staticmethod
    def _norm_item(it: dict, source: str, topic: str = "") -> dict | None:
        bvid = it.get("bvid") or it.get("bv_id") or ""
        if not bvid:
            return None
        owner = it.get("owner")
        if isinstance(owner, dict):
            owner_name = owner.get("name") or ""
        elif isinstance(owner, str):
            owner_name = owner
        else:
            owner_name = it.get("author") or ""
        return {
            "bvid": bvid,
            "title": re.sub(r"<[^>]+>", "", it.get("title") or ""),
            "owner": {"name": owner_name},
            "desc": re.sub(r"<[^>]+>", "", it.get("desc") or it.get("description") or ""),
            "aid": it.get("aid") or 0,
            "pubdate": it.get("pubdate") or it.get("ctime") or 0,
            "topic": topic or it.get("tname") or "",
            "source": source,
            "keyword": "",
        }

    def _discover_pool_api(self) -> list[dict]:
        """公共接口取候选。

        按权重抽 2 个来源：分区排行最宽、相关推荐能“顺着兴趣往外扩”、
        热门偏时事（容易重复），入站必刷是固定池（偶尔来一次）。
        """
        weights = {"ranking": 0.45, "related": 0.35, "popular": 0.10, "precious": 0.10}
        picked: list[str] = []
        names = list(weights)
        for _ in range(2):
            total = sum(weights[n] for n in names) or 1.0
            roll = random.random() * total
            acc = 0.0
            for n in names:
                acc += weights[n]
                if roll <= acc:
                    picked.append(n)
                    names.remove(n)
                    break
        pool: list[dict] = []
        for name in picked:
            try:
                if name == "popular":
                    data = self._get("https://api.bilibili.com/x/web-interface/popular"
                                     f"?ps=50&pn={random.randint(1, 2)}")
                    raw = (data.get("data") or {}).get("list") or []
                    pool += [v for v in (self._norm_item(it, "热门") for it in raw) if v]
                elif name == "ranking":
                    # 分区榜一次取两个不同分区，题材更散
                    for topic, rid in random.sample(list(self.RANK_RIDS.items()),
                                                    k=min(2, len(self.RANK_RIDS))):
                        data = self._get("https://api.bilibili.com/x/web-interface/ranking/v2"
                                         f"?rid={rid}&type=all")
                        raw = (data.get("data") or {}).get("list") or []
                        pool += [v for v in (self._norm_item(it, f"排行·{topic}", topic)
                                             for it in raw) if v]
                elif name == "precious":
                    data = self._get("https://api.bilibili.com/x/web-interface/popular/"
                                     "precious?page_size=50&page=1")
                    raw = (data.get("data") or {}).get("list") or []
                    pool += [v for v in (self._norm_item(it, "入站必刷", "入站必刷")
                                         for it in raw) if v]
                elif name == "related":
                    seed = self.cfg.get("last_bvid") or ""
                    if seed:
                        data = self._get("https://api.bilibili.com/x/web-interface/archive/"
                                         f"related?bvid={seed}")
                        raw = data.get("data") or []
                        pool += [v for v in (self._norm_item(it, "相关推荐")
                                             for it in raw) if v]
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 发现源 {name} 失败: {str(exc)[:80]}")
        # 资讯类容易是时事/争议话题，先过滤掉，免得她跑去评论惹麻烦
        skip_topics = set(self.cfg.get("discover_skip_topics") or ["资讯", "热点", "日常"])
        block = self.cfg.get("discover_block_words") or [
            "政治", "大选", "涉华", "辱华", "封杀", "去世", "死亡", "枪击", "战争"]
        return [v for v in pool
                if v.get("topic") not in skip_topics
                and not any(w and w in v.get("title", "") for w in block)]

    def _recent_topics(self) -> list[str]:
        return [t for t in (self.cfg.get("recent_topics") or []) if t]

    def _remember_topic(self, topic: str) -> None:
        if not topic:
            return
        recent = self._recent_topics()
        recent.append(topic)
        self.cfg["recent_topics"] = recent[-12:]
        self._save_cfg()

    def _topic_fresh(self, topic: str) -> bool:
        window = int(self.cfg.get("diversity_window", 3))
        return topic not in self._recent_topics()[-window:]

    def _pick_discover(self) -> dict | None:
        """从公共接口的候选里挑一个，并避开最近刚看过的题材。"""
        pool = self._discover_pool_api()
        if not pool:
            return None
        seen = self._recently_seen()
        unseen = [v for v in pool if v["bvid"] not in seen] or pool
        fresh = [v for v in unseen if self._topic_fresh(v.get("topic") or "")]
        chosen = random.choice(fresh or unseen)
        self._remember_topic(chosen.get("topic") or "")
        logger.info(f"[bili] 发现[{chosen.get('source')}/{chosen.get('topic') or '#'}]"
                    f"：{chosen['title'][:30]}")
        return chosen

    def _pick_discover_search(self) -> dict | None:
        """拿“主题词 + 学到的兴趣”去搜，题材比推荐流宽。"""
        pool_kw = [k for k in (self.cfg.get("discovery_keywords")
                               or self.DISCOVER_KEYWORDS) if str(k).strip()]
        liked: list[str] = []
        try:
            prefs = self._prefs()
            liked = [t for t, s in sorted(prefs.items(), key=lambda kv: -kv[1])
                     if s > 0.3][:8]
        except Exception:  # noqa: BLE001
            pass
        if not pool_kw and not liked:
            return None
        keyword = random.choice(pool_kw + liked)
        try:
            found = self._search_videos(keyword)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 发现搜索「{keyword}」失败: {str(exc)[:80]}")
            return None
        seen = self._recently_seen()
        pool = [v for v in found if v.get("bvid") and v["bvid"] not in seen]
        if not pool:
            return None
        chosen = random.choice(pool)
        chosen["keyword"] = keyword
        chosen["topic"] = keyword
        chosen["source"] = "主题搜索"
        self._remember_topic(keyword)
        logger.info(f"[bili] 发现搜索[{keyword}]：{chosen['title'][:30]}")
        return chosen

    def _recently_seen(self) -> set[str]:
        """返回冷却期内的 bvid（兼容旧的 list 格式）。"""
        days = float(self.cfg.get("dedupe_days", 7))
        cutoff = time.time() - days * 86400
        seen = self.cfg.get("seen") or []
        if isinstance(seen, dict):
            out = {bv for bv, ts in seen.items() if float(ts or 0) > cutoff}
            self.cfg["seen"] = {bv: ts for bv, ts in seen.items() if float(ts or 0) > cutoff}
            return out
        # 旧格式：纯列表，没有时间戳，全部按“刚看过”处理
        if seen:
            self.cfg["seen"] = {bv: time.time() for bv in seen}
        return set(seen)
    def _mark_seen(self, bvid: str) -> None:
        seen = self.cfg.get("seen") or {}
        if not isinstance(seen, dict):
            seen = {bv: time.time() for bv in seen}
        seen[bvid] = time.time()
        # 只留冷却期内的，文件不会膨胀
        cutoff = time.time() - float(self.cfg.get("dedupe_days", 7)) * 86400 - 86400
        self.cfg["seen"] = {bv: ts for bv, ts in seen.items() if float(ts or 0) > cutoff}
        self._save_cfg()
    def _pick_video_feed(self) -> dict | None:
        """首页推荐流：往下滑着刷，从当前屏里挑一个没看过的（不限定关键词）。"""
        if bili_web is None:
            return None
        # 看完上一个视频后要真的回首页，不然会在视频页里上下滑
        if not bili_web.open_home():
            logger.warning("[bili] 回不到首页，这轮算了")
            return None
        time.sleep(1.0)
        bili_web.wait_feed(15)
        # 接着上次的位置往下滑，别每次都从顶部重新刷
        y = int(self.cfg.get("feed_y") or 0)
        try:
            bili_web.scroll_to(y)
        except Exception:  # noqa: BLE001
            pass
        seen = self._recently_seen()
        # 先往下滑 1-3 屏（像人一样慢慢往下翻），再从当前屏挑
        rounds = random.randint(1, 3)
        st = bili_web.scroll_feed(rounds)
        items = st.get("items") or []
        pool = [i for i in items if i["bvid"] not in seen and i.get("title")]
        visible = [i for i in pool if i.get("visible")]
        pick_from = visible or pool
        if not pick_from:
            logger.info("[bili] 这一屏没新的，继续往下滑")
            st = bili_web.scroll_until_new(seen, max_rounds=int(self.cfg.get("feed_scroll_rounds", 6)))
            items = st.get("items") or []
            pool = [i for i in items if i["bvid"] not in seen and i.get("title")]
            pick_from = [i for i in pool if i.get("visible")] or pool
        self.cfg["feed_y"] = int(st.get("y") or y)
        self._save_cfg()
        if not pick_from:
            logger.info("[bili] 推荐流里没有新卡片了，回到顶部重来")
            self.cfg["feed_y"] = 0
            self._save_cfg()
            bili_web.scroll_to(0)
            st = bili_web.scroll_until_new(seen, max_rounds=4)
            pick_from = [i for i in (st.get("items") or []) if i["bvid"] not in seen]
        if not pick_from:
            return None
        chosen = random.choice(pick_from)
        logger.info(f"[bili] 推荐流挑中（y={chosen.get('y')}）：{chosen['title'][:30]}")
        return {
            "bvid": chosen["bvid"],
            "title": chosen["title"],
            "owner": {"name": ""},
            "desc": "",
            "aid": 0,
            "pubdate": 0,
            "keyword": "",
        }
    def _pick_video(self) -> dict | None:
        keyword_mode = bool(self.cfg.get("keyword_mode", False))
        keywords = [k for k in (self.cfg.get("keywords") or []) if str(k).strip()]

        # 关键词模式：先按主人给的关键词搜（关掉就永远走推荐流）
        if keyword_mode and keywords:
            keyword = random.choice(keywords)
            seen = self._recently_seen()
            for _ in range(3):
                try:
                    found = self._search_videos(keyword)
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"[bili] 搜索「{keyword}」失败: {exc}")
                    break
                pool = [v for v in found if v["bvid"] not in seen] or found
                if pool:
                    chosen = random.choice(pool)
                    chosen["keyword"] = keyword
                    return chosen
            logger.info(f"[bili] 「{keyword}」没搜到新视频，退回推荐流")

        # ---- 多源发现：不再只吃推荐流 ----
        if self.cfg.get("discover_enabled", True):
            try:
                if random.random() < float(self.cfg.get("discover_probability", 0.45)):
                    got = self._pick_discover()
                    if got:
                        return got
                    logger.info("[bili] 发现流没挑到，继续下一路")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 发现流失败: {str(exc)[:100]}")

        # ---- 主题搜索：用关键词池 + 学到的兴趣扩题材 ----
        if self.cfg.get("discover_search_enabled", True):
            try:
                if random.random() < float(self.cfg.get("discover_search_probability", 0.2)):
                    got = self._pick_discover_search()
                    if got:
                        return got
                    logger.info("[bili] 主题搜索没挑到，继续下一路")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 主题搜索失败: {str(exc)[:100]}")

        # 主人收藏：开了之后偶尔看看他收藏过的东西（只读）
        if self.cfg.get("owner_fav_enabled") and random.random() < 0.2:
            try:
                favs = self._owner_favs(20)
                seen = self._recently_seen()
                pool = [v for v in favs if v["bvid"] and v["bvid"] not in seen] or favs
                if pool:
                    chosen = random.choice(pool)
                    chosen["keyword"] = "主人收藏"
                    logger.info(f"[bili] 从主人收藏里挑：{chosen['title'][:30]}")
                    return chosen
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 读主人收藏失败: {exc}")

        # 推荐流：概率可调（0 = 完全不用账号画像）
        feed_p = float(self.cfg.get("feed_probability", 0.3))
        if (self.cfg.get("feed_mode", True) and self._web_ready()
                and random.random() < feed_p):
            try:
                got = self._pick_video_feed()
                if got:
                    return got
                logger.info("[bili] 推荐流没挑出视频，退回接口")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 推荐流刷失败: {exc}")

        items: list[dict] = []
        for url in (
            "https://api.bilibili.com/x/web-interface/popular?ps=30&pn=1",
            "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all",
        ):
            try:
                data = self._get(url)
                items = (data.get("data") or {}).get("list") or []
                if items:
                    break
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 取流失败 {url}: {exc}")
        if not items and self._web_ready() and bili_search_web is not None:
            # 取流也被拦时，用浏览器随便搜一个她喜欢的词
            prefs = self._prefs()
            liked = [t for t, s in sorted(prefs.items(), key=lambda kv: -kv[1]) if s > 0.5]
            kw = (liked[0] if liked else "AI")
            try:
                found = bili_search_web.search(kw, 12)
                items = [{"bvid": f["bvid"], "title": f.get("title", ""),
                          "owner": {"name": ""}, "desc": ""} for f in found]
                logger.info(f"[bili] 退回浏览器搜索「{kw}」拿到 {len(items)} 条")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 兜底搜索失败: {exc}")
        if not items:
            return None
        seen = self._recently_seen()
        pool = [v for v in items[:40] if v.get("bvid") not in seen] or items[:40]
        chosen = random.choice(pool)
        chosen["keyword"] = ""
        return chosen
    def _top_comments(self, aid: int) -> list[str]:
        try:
            data = self._get(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=8")
            replies = (data.get("data") or {}).get("replies") or []
            return [r["content"]["message"][:80] for r in replies[:3]]
        except Exception:  # noqa: BLE001
            return []
    def _topic_of(self, title: str, desc: str, keyword: str = "") -> str:
        text = f"{title} {desc} {keyword}"
        best, hits = "杂项", 0
        for topic, words in self.TOPIC_WORDS.items():
            n = sum(1 for w in words if w.lower() in text.lower())
            if n > hits:
                best, hits = topic, n
        return best
    def _prefs(self) -> dict[str, float]:
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists():
                return {}
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute("CREATE TABLE IF NOT EXISTS prefs (topic TEXT PRIMARY KEY,"
                             " score REAL NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0)")
                return {r[0]: r[1] for r in conn.execute("SELECT topic, score FROM prefs")}
        except Exception:  # noqa: BLE001
            return {}
    def _update_pref(self, topic: str, delta: float) -> None:
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists():
                return
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute("CREATE TABLE IF NOT EXISTS prefs (topic TEXT PRIMARY KEY,"
                             " score REAL NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0)")
                row = conn.execute("SELECT score FROM prefs WHERE topic=?", (topic,)).fetchone()
                score = (row[0] if row else 0.0) + delta
                score = max(-5.0, min(5.0, score))
                conn.execute(
                    "INSERT INTO prefs(topic, score, updated_at) VALUES (?,?,?) "
                    "ON CONFLICT(topic) DO UPDATE SET score=excluded.score, updated_at=excluded.updated_at",
                    (topic, score, time.time()),
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 更新喜好失败: {exc}")
    def _taste_profile(self, limit: int = 5) -> str:
        prefs = self._prefs()
        if not prefs:
            return "（还没有形成明确口味，先凭直觉）"
        good = sorted([p for p in prefs.items() if p[1] > 0.3], key=lambda x: -x[1])[:limit]
        bad = sorted([p for p in prefs.items() if p[1] < -0.3], key=lambda x: x[1])[:limit]
        parts = []
        if good:
            parts.append("喜欢：" + "、".join(f"{t}({s:+.1f})" for t, s in good))
        if bad:
            parts.append("不喜欢：" + "、".join(f"{t}({s:+.1f})" for t, s in bad))
        return "\n".join(parts) if parts else "（口味还比较中立）"
    async def _score_video(self, title: str, owner: str, desc: str, comments: list[str]) -> tuple[float, str]:
        """让她按自己的口味给这个视频打分（0-10），并说理由。"""
        provider = self.context.get_using_provider()
        if not provider:
            return 5.0, "没想法"
        prompt = (
            f"你的口味档案：\n{self._taste_profile()}\n\n"
            f"视频：《{title}》\nUP主：{owner}\n简介：{desc[:200]}\n"
            f"评论：{' / '.join(c[:50] for c in comments[:3])}\n\n"
            "按你现在的口味给这个视频打分（0-10，5 是一般），并说一句为什么。\n"
            "严格输出两行：\n分数：<数字>\n理由：<一句话>"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt=(
                    "你是「大肥鱼」，蓝白鲸鱼娘，有自己稳定但不僵化的审美：喜欢AI技术、做饭手工、猫、"
                    "深夜里的安静视频，讨厌营销号和标题党。打分要真实，别都打高分。"
                ),
            )
            bill_llm("bili_feed", resp)
            raw = (resp.completion_text or "").strip()
            m = re.search(r"分数[:：]\s*([0-9]+(?:\.[0-9]+)?)", raw)
            r = re.search(r"理由[:：]\s*(.+)", raw)
            score = float(m.group(1)) if m else 5.0
            reason = r.group(1).strip()[:60] if r else ""
            return max(0.0, min(10.0, score)), reason
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 打分失败: {exc}")
            return 5.0, "说不上来"
    def _keyword_mode(self) -> bool:
        return bool(self.cfg.get("keyword_mode", False))
    def _owner_favs(self, limit: int = 20) -> list[dict]:
        if bili_api is None:
            return []
        now = time.time()
        if self._fav_cache and now - self._fav_cache[0] < 300:
            return self._fav_cache[1][:limit]
        mid = str(self.cfg.get("owner_fav_mid") or "35111335")
        items, why = bili_api.owner_favs(mid, max(60, limit))
        if why:
            logger.info(f"[bili] 读主人收藏：{why}")
        # 统一成推荐流那种形状（owner 是 dict、带 aid），否则下游 .get 会崩
        items = [{
            "bvid": v.get("bvid") or "",
            "aid": int(v.get("aid") or 0),
            "title": v.get("title") or "",
            "owner": {"name": v.get("owner") or ""},
            "desc": v.get("intro") or "",
            "pubdate": int(v.get("fav_time") or 0),
        } for v in items if isinstance(v, dict)]
        self._fav_cache = (now, items)
        return items[:limit]
