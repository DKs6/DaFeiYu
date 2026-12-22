"""让回复像真人打字：一句一条，分多条发。

规则：
- 短回复（一句）原样发；
- 多句就按句号/问号/省略号/换行拆开，每句一条，间隔 0.8–2.2 秒；
- 单句太长（超过手机一行宽度）时折行，断点优先落在标点/空格，
  **绝不切进颜文字中间**——上一行括号没闭合就把下一段接回去；
- 整条回复有字数硬上限（防 deepseek 写攻略长文刷屏）；
- 最多拆 4 条，避免刷屏；
- 如果这条要转语音（用户说了"发语音"），不拆，让语音插件整段念。
"""
from __future__ import annotations

import asyncio
import random
import re
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star

VOICE_KEYWORDS = ("语音", "说句话", "说一句", "开麦", "念一下")
MAX_CHUNKS = 4
BUBBLE_COLS = 34          # 手机一行约 17 个全角字：超了就折行
SENT_RE = re.compile(r"[^。！？…!?\n]+[。！？…!?]*")


def _cols(text: str) -> int:
    """显示宽度：中文/全角算 2 列，其余 1 列。"""
    return sum(2 if ord(c) > 0x2E80 else 1 for c in text)


def _is_kao(c: str) -> bool:
    """颜文字构件：符号类（汉字、字母数字、中文标点、空白都不算）。"""
    if not c or c.isspace():
        return False
    if 0x4E00 <= ord(c) <= 0x9FFF:
        return False
    if c.isascii() and c.isalnum():
        return False
    return c not in "，。！？、；：…—·「」『』《》"


PUNCT_BREAK = "，。！？、；：.!?~～ "


def _merge_kaomoji(parts: list[str]) -> list[str]:
    """上一段括号没闭合（被切在颜文字里）就把下一段接回来。"""
    out: list[str] = []
    for part in parts:
        if out:
            depth = 0
            for ch in out[-1]:
                if ch in "（([【":
                    depth += 1
                elif ch in "）)]】":
                    depth = max(0, depth - 1)
            if depth > 0:
                out[-1] += part
                continue
        out.append(part)
    return out


def _wrap(line: str, max_cols: int = BUBBLE_COLS) -> list[str]:
    """超宽折行：断点优先落在标点/空格上，绝不切进颜文字中间。"""
    if _cols(line) <= max_cols:
        return [line]
    out: list[str] = []
    rest = line
    while _cols(rest) > max_cols:
        col, cut = 0, 0
        for i, ch in enumerate(rest):
            w = 2 if ord(ch) > 0x2E80 else 1
            if col + w > max_cols:
                cut = i
                break
            col += w
        if cut <= 0:
            break
        best = cut
        # 断点前 8 个字内有标点就用标点，读起来更自然
        for j in range(cut, max(1, cut - 8), -1):
            if rest[j - 1] in PUNCT_BREAK:
                best = j
                break
        # 两侧都是颜文字构件 = 切在颜文字内部，往前挪到能断的地方
        while best > 1 and _is_kao(rest[best - 1]) and _is_kao(rest[best]):
            best -= 1
        out.append(rest[:best])
        rest = rest[best:]
    if rest:
        out.append(rest)
    return out or [line]


def _pack(bubbles: list[str], max_cols: int = BUBBLE_COLS) -> list[str]:
    """相邻两条能塞进一行就合并（只在条数超限时用，先保住内容再谈刷屏）。"""
    out: list[str] = []
    for b in bubbles:
        if out and _cols(out[-1]) + _cols(b) <= max_cols:
            out[-1] += b
        else:
            out.append(b)
    return out


def _truncate_cols(text: str, max_cols: int = BUBBLE_COLS) -> str:
    """按显示宽度截断并补省略号（2 列留给省略号）。"""
    out: list[str] = []
    used = 0
    for ch in text:
        w = 2 if ord(ch) > 0x2E80 else 1
        if used + w > max_cols - 2:
            break
        out.append(ch)
        used += w
    return "".join(out).rstrip("，、；：") + "…"


def split_bubbles(text: str) -> list[str]:
    """一条回复 → 手机风格的多条短消息。

    句子切开 → 每句按显示宽度折行（颜文字不断行）→ 超条数先合并、再截断。
    """
    raw = [p.strip() for p in SENT_RE.findall(text or "") if p and p.strip()]
    if not raw:
        return []
    # 纯标点（"……" "。"）挂到下一句前面；其余一句一条，不再合并
    cleaned: list[str] = []
    prefix = ""
    for part in raw:
        if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", part):
            prefix += part
            continue
        cleaned.append(prefix + part)
        prefix = ""
    if prefix and cleaned:
        cleaned[-1] += prefix

    bubbles: list[str] = []
    for seg in _merge_kaomoji(cleaned):
        bubbles.extend(_wrap(seg))
    bubbles = [b for b in bubbles if b.strip()]
    if not bubbles:
        return []
    if len(bubbles) > MAX_CHUNKS:
        bubbles = _pack(bubbles)                       # 先合并，别急着丢字
    if len(bubbles) > MAX_CHUNKS:
        tail = "".join(bubbles[MAX_CHUNKS - 1:])       # 实在太多才截断
        bubbles = bubbles[:MAX_CHUNKS - 1] + [_truncate_cols(tail)]
    return bubbles

# 语音模式文件（和 dafeiyu_voice 共用）
MODE_FILE = Path(r"C:\Users\86178\Documents\deepseek-harness\default-workspace\DaFeiYu\qq\astrbot\data\plugin_data\dafeiyu_voice\mode.json")


def decide_speak(event: AstrMessageEvent) -> bool:
    """决定这一条要不要转语音（和 dafeiyu_voice 用同一份配置和同一个决定）。"""
    try:
        import json

        cfg = json.loads(MODE_FILE.read_text(encoding="utf-8")) if MODE_FILE.exists() else {}
    except Exception:  # noqa: BLE001
        cfg = {}
    mode = cfg.get("mode", "sometimes")
    if mode == "off":
        return False
    if mode == "always":
        return True
    if mode == "keyword":
        return any(k in incoming_text(event) for k in VOICE_KEYWORDS)
    if mode == "sometimes":
        try:
            return random.random() < float(cfg.get("probability", 0.15))
        except (TypeError, ValueError):
            return random.random() < 0.15
    return False


def incoming_text(event: AstrMessageEvent) -> str:
    """从消息链里取用户说的话（message_str 有时是空的）。"""
    parts = []
    try:
        for seg in event.get_messages():
            if isinstance(seg, Plain):
                parts.append(seg.text or "")
    except Exception:  # noqa: BLE001
        pass
    return "".join(parts) or (event.message_str or "")


class Humanize(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}

    @staticmethod
    def strip_tail(text: str) -> str:
        """去掉句尾的句号（"你好。" -> "你好"）。"""
        return re.sub(r"[。\.]+$", "", (text or "").strip()).strip()

    @staticmethod
    def unwrap_list(text: str) -> list[str] | None:
        """模型偶尔会把多句回复写成 Python 列表字符串，把它还原成句子。"""
        t = (text or "").strip()
        if not (t.startswith("[") and t.endswith("]")):
            return None
        try:
            import ast

            val = ast.literal_eval(t)
        except Exception:  # noqa: BLE001
            return None
        if isinstance(val, (list, tuple)) and val and all(isinstance(x, str) for x in val):
            return [x.strip() for x in val if x and x.strip()]
        return None

    @filter.on_decorating_result()
    async def split_reply(self, event: AstrMessageEvent) -> None:
        try:
            result = event.get_result()
            if not result or not result.chain:
                return
            # 模型把回复写成 ["...", "..."] 时，先拆回正常文字再处理
            for comp in result.chain:
                if isinstance(comp, Plain):
                    unwrapped = self.unwrap_list(comp.text)
                    if unwrapped:
                        comp.text = "".join(unwrapped)
            # 先把链里所有文字组件的句尾句号去掉
            for comp in result.chain:
                if isinstance(comp, Plain):
                    comp.text = self.strip_tail(comp.text)
            if len(result.chain) != 1 or not isinstance(result.chain[0], Plain):
                return
            text = (result.chain[0].text or "").strip()
            if len(text) < 6:
                return

            incoming = incoming_text(event).strip()
            speak = decide_speak(event)
            setattr(event, "_dafeiyu_speak", speak)  # 和语音插件共用这个决定
            if speak:
                return  # 整段交给语音插件念，不拆

            parts = split_bubbles(text)
            if len(parts) < 2:
                return

            result.chain = [Plain(parts[0])]
            asyncio.create_task(self._send_rest(event.unified_msg_origin, parts[1:]))
            logger.info(f"[human] 拆成 {len(parts)} 条发送")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[human] 拆分失败: {exc}")

    async def _send_rest(self, umo: str, parts: list[str]) -> None:
        for part in parts:
            await asyncio.sleep(random.uniform(0.8, 2.2))
            try:
                await self.context.send_message(umo, MessageChain([Plain(self.strip_tail(part))]))
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[human] 后续片段发送失败: {exc}")
