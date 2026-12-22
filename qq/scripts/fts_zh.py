"""中文 FTS5 适配：unicode61 不切汉字，整句会变成一个 token，BM25 直接失效。

做法：写入时把文本切成**相邻二字组**（去重、空格分隔）存进 FTS 的 grams 列；
查询时把查询串同样切成二字组用 OR 检索，再由 bm25() 排序。

为什么不用别的：
- trigram 分词器要求查询 ≥3 字符，中文两字词（加班 / 火锅 / 火羽）用不了；
- jieba 要维护词典，且新词（人名、梗）永远缺；
- 二字组零依赖、零模型，2 字查询天然命中。

英文/数字串按顺序相邻的 phrase 匹配，等价于整词子串。
"""
from __future__ import annotations

import re

_WS_RE = re.compile(r"\s")


def bigrams(s: str) -> str:
    """文本 → 相邻二字组（空格分隔、去重保序）。单字符输入返回空串。"""
    s = _WS_RE.sub("", s or "")
    if len(s) < 2:
        return ""
    return " ".join(dict.fromkeys(s[i:i + 2] for i in range(len(s) - 1)))


def grams_query(q: str) -> str:
    """查询串 → FTS MATCH 表达式；没有可用二字组时返回空串（调用方走 LIKE 兜底）。"""
    s = _WS_RE.sub("", q or "")
    if not s:
        return ""
    if s.isascii():
        if len(s) < 2:
            return f'"{s}"'
        return '"' + " ".join(s[i:i + 2] for i in range(len(s) - 1)) + '"'
    grams = dict.fromkeys(s[i:i + 2] for i in range(len(s) - 1))
    return " OR ".join(f'"{g}"' for g in grams)
