"""反「鱼八股」：检测并规避那套被评论区讨厌的模板腔。

参考 B站 BV1W6nq6AEm5 的观点：一堆大肥鱼账号的评论
「遣词造句方式单一、同质化程度高、人机感强」，
典型句式是「这条我认…」「我记下了…」「这是本鱼最喜欢的一句话」。
"""
from __future__ import annotations

import random
import re

# 出现就算八股的短语（命中一个就重写）
BANNED = [
    "看下来", "看起来像", "整体来说", "整体上", "讲的是", "说的是",
    "这期视频", "这个视频讲", "本期视频", "视频讲了", "视频讲的是",
    "我记下了", "这条我认", "本鱼", "本肥鱼", "作为一条鱼", "作为一只鱼",
    "学到了一课", "学到了很多", "受益匪浅", "干货满满", "值得一看", "强烈推荐",
    "总结一下", "综上所述", "总而言之", "不得不说", "看完之后我",
    "感谢up", "感谢UP", "感谢分享", "辛苦了", "已三连", "一键三连",
    "作为一个AI", "作为人工智能", "我是一只鲸鱼", "我叫大肥鱼",
    "我们一起期待", "希望up", "希望UP",
]

# 结构上也不要的
PATTERNS = [
    (re.compile(r"^(看下来|看起来|整体|整个视频|这个视频|这期|本期|视频里)"), "开头是总结腔（看下来/整体/这期…）"),
    (re.compile(r"^[^。！？\n]{0,6}(这期|这个|本期)视频"), "开头就是“这期视频”"),
    (re.compile(r"[。！？]\s*(总之|综上|总而言之)"), "结尾套话"),
    (re.compile(r"^[@\w\u4e00-\u9fa5]+\s*(这期|这个)视频"), "@之后接“这期视频”"),
    (re.compile(r"^[：:]\s*"), "冒号开头"),
    (re.compile(r"(.)\1{3,}"), "重复字符堆叠"),
]

# 换一种开场白（每次随机挑一种，免得句式雷同）
OPENINGS = [
    "从一个具体细节切入（比如画面里某样东西、某人说的一句话）",
    "直接说你的感受，别铺垫",
    "吐槽一个小地方，语气随便",
    "讲你自己类似的经历，两三个字就带过",
    "问一个问题（真好奇那种，不是 rhetorical）",
    "说一句只有认真看了才会注意到的观察",
    "接住视频里的一个梗/弹幕",
]

TONE_HINTS = [
    "像刷手机时随手打的一句话，不是作业",
    "别总结视频内容，观众自己看过",
    "句子短一点，中间可以断",
    "少用形容词，多用具体名词",
    "不要每句都完整，允许省略主语",
]


def opening(text: str, n: int = 6) -> str:
    """取开头几个字，用来查"是不是和最近几条一个套路"。"""
    clean = re.sub(r"^@\S+\s*", "", (text or "").strip())
    clean = re.sub(r"[\s，。！？,.!?]", "", clean)
    return clean[:n]


def check(text: str, recent_openings: list[str] | None = None) -> list[str]:
    """返回命中的八股特征；空列表说明还行。"""
    hits: list[str] = []
    low = (text or "")
    for phrase in BANNED:
        if phrase in low:
            hits.append(f"套话：{phrase}")
    for pattern, label in PATTERNS:
        if pattern.search(low):
            hits.append(label)
    if len(low) > 120:
        hits.append("太长（超过 120 字，像小作文）")
    if low.count("！") >= 3:
        hits.append("感叹号太多")
    if recent_openings:
        head = opening(low, 4)
        if head and any(head == o[:4] for o in recent_openings if o):
            hits.append(f"开头和最近某条一样（{head}）")
    return hits


def opening_hint() -> str:
    return random.choice(OPENINGS)


def tone_hint() -> str:
    return random.choice(TONE_HINTS)


GOOD_EXAMPLES = [
    "那个音效我循环了三遍，太洗脑了",
    "看到他拿胶带缠天线的时候我笑出声，小时候也这么干过",
    "所以这玩意儿到底能不能离线用，有人试过吗",
    "第 4 分钟那个转折没看懂，是剪辑跳了吗",
    "配色好看，别的先不说",
]

BAD_EXAMPLES = [
    "这期视频讲的是 XX，看完我学到了很多，感谢UP分享！",
    "看下来是讲一个关于 XX 的故事，整体节奏不错，值得一看",
    "这条我认，本鱼最喜欢的一句话就是这句，记下了",
]


def examples_block() -> str:
    good = "\n".join(f"  ✓ {g}" for g in GOOD_EXAMPLES)
    bad = "\n".join(f"  ✗ {b}" for b in BAD_EXAMPLES)
    return f"像这样写（真实、具体、短）：\n{good}\n别像这样（模板腔）：\n{bad}"


def too_long(text: str, limit: int = 60) -> bool:
    return len(text or "") > limit


def compress_prompt(text: str, limit: int = 60) -> str:
    return (f"这条评论太长了（{len(text)} 字）：\n「{text[:120]}」\n"
            f"压缩到 {limit} 字以内，保留最具体的那个点，删掉所有铺垫和总结。只输出这一条。")


def rewrite_prompt(bad: str, hits: list[str]) -> str:
    return (
        "你刚写的是八股文，评论区最讨厌这种：\n"
        f"「{bad[:80]}」\n"
        f"问题：{'；'.join(hits[:3])}\n"
        "重写这一条：换一个切入角度，别总结视频、别用套话、别自我介绍，"
        "长度 15-60 字，像随手打的。只输出重写后的评论正文，不要解释。"
    )
