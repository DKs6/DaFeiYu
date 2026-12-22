"""读链接：把 B站/抖音/快手/小红书/网页 的内容读进提示词，让她能聊。

原则：**不下载视频、不转发文件**，只取文字信息（标题/作者/简介/热评）。
优先级：
1. B站 → 官方 API（标题、UP、时长、播放、简介、热评）
2. 抖音/快手/小红书/其它 → yt-dlp --dump-json（标题、作者、简介、时长）
3. 再不行 → 抓网页的 og:title / og:description / <title>
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"
URL_RE = re.compile(r"https?://[^\s，。！？、\"'）)】]+")
BV_RE = re.compile(r"BV[0-9A-Za-z]{10}")
MAX_LINKS = 2

# 真正的内容站
CONTENT_HOSTS = (
    "bilibili.com", "b23.tv", "douyin.com", "iesdouyin.com", "kuaishou.com",
    "xhslink.com", "xiaohongshu.com", "weibo.com", "weibo.cn", "youtube.com",
    "youtu.be", "tiktok.com", "twitter.com", "x.com", "acfun.cn", "zhihu.com",
)
# 卡片里的图标/封面等资源
ASSET_HINTS = (
    "open.gtimg.cn", "qpic.cn", "gtimg.cn", "qlogo.cn", "bdimg.com",
    "douyinpic.com", "kwaicdn.com", "hdslb.com", "biliimg.com",
)
ASSET_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".mp4")


def pick_content_url(text: str) -> str:
    """从一段文本/JSON 里挑出真正的内容链接，别把卡片图标当视频。"""
    urls = URL_RE.findall(text or "")
    for u in urls:
        low = u.lower()
        if any(h in low for h in CONTENT_HOSTS) and not low.endswith(ASSET_EXTS):
            return u
    for u in urls:
        low = u.lower()
        if any(a in low for a in ASSET_HINTS) or low.endswith(ASSET_EXTS):
            continue
        return u
    return ""


def _get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": "https://www.bilibili.com/",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _bili_context(url: str) -> str:
    m = BV_RE.search(url)
    if not m:
        return ""
    bvid = m.group(0)
    data = json.loads(_get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").decode("utf-8"))
    d = data.get("data") or {}
    if not d:
        return ""
    dur = int(d.get("duration") or 0)
    stat = d.get("stat") or {}
    lines = [
        "平台：B站",
        f"标题：{d.get('title', '')}",
        f"UP主：{(d.get('owner') or {}).get('name', '')}",
        f"时长：{dur // 60}分{dur % 60}秒",
        f"播放：{stat.get('view', 0)}，弹幕：{stat.get('danmaku', 0)}",
    ]
    desc = re.sub(r"\s+", " ", d.get("desc") or "")[:300]
    if desc:
        lines.append(f"简介：{desc}")
    try:
        r = json.loads(_get(f"https://api.bilibili.com/x/v2/reply?type=1&oid={d.get('aid')}&sort=2&ps=5").decode("utf-8"))
        replies = (r.get("data") or {}).get("replies") or []
        if replies:
            lines.append("热门评论：" + " / ".join(x["content"]["message"][:80] for x in replies[:3]))
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(lines)


def _ytdlp_context(url: str) -> str:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--dump-json", "--skip-download",
             "--no-playlist", "--socket-timeout", "20", url],
            capture_output=True, timeout=90,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return ""
        info = json.loads(proc.stdout.decode("utf-8", "replace").splitlines()[0])
        dur = int(info.get("duration") or 0)
        lines = [
            f"平台：{info.get('extractor_key') or info.get('extractor') or '未知'}",
            f"标题：{info.get('title') or ''}",
            f"作者：{info.get('uploader') or info.get('creator') or ''}",
        ]
        if dur:
            lines.append(f"时长：{dur // 60}分{dur % 60}秒")
        for key in ("description", "caption"):
            text = (info.get(key) or "").strip()
            if text:
                lines.append("简介：" + re.sub(r"\s+", " ", text)[:300])
                break
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"[link] yt-dlp 失败 {url}: {exc}")
        return ""


def _meta_content(html: str, key: str) -> str:
    """从任意 <meta ...> 里取 content，不要求属性顺序。"""
    for m in re.finditer(r"<meta\s+([^>]+?)/?>", html, re.I):
        attrs = m.group(1)
        low = attrs.lower()
        if key in low and "content=" in low:
            cm = re.search(r'content=["\']([^"\']*)', attrs, re.I)
            if cm:
                return re.sub(r"\s+", " ", cm.group(1)).strip()
    return ""


def _html_context(url: str) -> str:
    try:
        html = _get(url, timeout=20).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return ""
    title = _meta_content(html, "og:title") or _meta_content(html, "twitter:title")
    if not title:
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    desc = (_meta_content(html, "og:description") or _meta_content(html, "description")
            or _meta_content(html, "twitter:description"))
    if not (title or desc):
        return ""
    lines = ["平台：网页", f"标题：{title}"]
    if desc:
        lines.append(f"简介：{desc[:300]}")
    return "\n".join(lines)


def read_link(url: str) -> str:
    if "bilibili.com" in url or "b23.tv" in url or BV_RE.search(url):
        try:
            ctx = _bili_context(url)
            if ctx:
                return ctx
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[link] B站读取失败: {exc}")
    ctx = _ytdlp_context(url)
    if ctx:
        return ctx
    return _html_context(url)


class LinkReader(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}

    def _collect_text(self, event: AstrMessageEvent, prompt: str) -> str:
        text = prompt or ""
        try:
            for seg in event.get_messages():
                if isinstance(seg, Plain):
                    text += " " + (seg.text or "")
                elif seg.__class__.__name__ == "Json":
                    text += " " + json.dumps(getattr(seg, "data", {}), ensure_ascii=False)
        except Exception:  # noqa: BLE001
            pass
        return text

    @filter.event_message_type(filter.EventMessageType.ALL)
    async def fill_card_text(self, event: AstrMessageEvent) -> None:
        """QQ 分享卡片没有文字（日志里只有 [ComponentType.Json]），补一句文字让流程能继续。"""
        try:
            text = (event.message_str or "").strip()
            if text:
                return
            url = pick_content_url(self._collect_text(event, ""))
            if not url:
                return
            event.message_str = f"他分享了一个链接：{url}"
            logger.info(f"[link] 卡片消息补文字: {event.message_str[:90]}")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[link] 补文字失败: {exc}")

    @filter.on_llm_request()
    async def inject_link_content(self, event: AstrMessageEvent, req) -> None:
        text = self._collect_text(event, req.prompt or "")
        best = pick_content_url(text)
        if not best:
            return
        ctx = await asyncio.to_thread(read_link, best)
        if not ctx:
            logger.info(f"[link] 没读到内容: {best[:80]}")
            return
        req.system_prompt = (
            f"{req.system_prompt or ''}\n\n"
            "【他分享给你的内容】（你已经看过了，知道它讲了什么）\n\n"
            f"{ctx}\n\n"
            "你可以自然地聊聊这些内容：它在讲什么、你怎么看、哪句有意思。"
            "不要只回一个链接，也不要要求他再发一次。"
        )
        logger.info(f"[link] 注入了链接内容: {best[:80]}")
