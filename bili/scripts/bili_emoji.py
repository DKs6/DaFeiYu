"""B站评论可用的小表情（写成 [名字] 就会渲染成表情）。

只用确认过存在的常用那几个，别乱编名字——编错了会原样显示成 "[xxx]"。
"""
from __future__ import annotations

import random

# code: (含义, 适合的情绪)
EMOJI: dict[str, tuple[str, str]] = {
    "[tv_doge]": ("狗头", "调侃、不认真的吐槽"),
    "[tv_坏笑]": ("坏笑", "有点得意、逗人"),
    "[tv_点赞]": ("点赞", "认可别人"),
    "[doge]": ("狗头", "调侃"),
    "[笑哭]": ("笑哭", "好笑"),
    "[大笑]": ("大笑", "真的好笑"),
    "[微笑]": ("微笑", "客气、友好"),
    "[星星眼]": ("星星眼", "期待、喜欢"),
    "[打call]": ("打call", "支持、捧场"),
    "[给心心]": ("比心", "亲近、喜欢"),
    "[脸红]": ("脸红", "被夸到"),
    "[思考]": ("思考", "疑惑、琢磨"),
    "[惊讶]": ("惊讶", "没想到"),
    "[鼓掌]": ("鼓掌", "称赞"),
    "[OK]": ("OK", "答应"),
}

MOODS = {
    "happy": ["[笑哭]", "[大笑]", "[星星眼]", "[鼓掌]", "[tv_doge]"],
    "warm": ["[给心心]", "[微笑]", "[打call]", "[tv_点赞]"],
    "curious": ["[思考]", "[惊讶]"],
    "smug": ["[tv_doge]", "[tv_坏笑]", "[doge]"],
}


def pick(mood: str = "happy", n: int = 1) -> list[str]:
    pool = MOODS.get(mood) or list(EMOJI)
    pool = [p for p in pool if p in EMOJI]
    return random.sample(pool, min(n, len(pool)))


def menu(limit: int = 8) -> str:
    """给模型看的清单。"""
    items = list(EMOJI.items())[:limit]
    return "、".join(f"{code}（{desc}）" for code, (desc, _) in items)


def mood_for(score: float, reason: str = "") -> str:
    if score >= 8:
        return "happy"
    if score <= 4:
        return "curious"
    if any(k in (reason or "") for k in ("可爱", "喜欢", "舒服", "感动")):
        return "warm"
    return "smug" if random.random() < 0.3 else "happy"
