"""按需语音：本地 GPT-SoVITS 克隆音色 + 情绪参考库。

GPT-SoVITS 是零样本克隆，**语气几乎完全来自参考音频**。所以：
- `voice_refs\\lib\\manifest.json` 里有一批从语音合集切出来的参考（带情绪标签和文本）；
- 每次合成按回复内容挑一个"情绪桶"里的参考（同桶随机，避免总用同一条）；
- 再叠加 ±5% 语速抖动。

优先 CosyVoice（9882）；没起来时退回 AstrBot 已配置的 TTS（Edge）。
"""
from __future__ import annotations

import asyncio
import io
import json
import random
import re
import time
import wave
from pathlib import Path

import aiohttp
import numpy as np

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import Plain, Record
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_data_path, get_astrbot_temp_path

KEYWORDS = ("语音", "说句话", "说一句", "开麦", "念一下")

# ---------- A. 口语化 ----------
# 书面词 → 口语词
SPOKEN_MAP = [
    ("因此", "所以"), ("此外", "还有"), ("然而", "不过"), ("并且", "而且"),
    ("非常", "特别"), ("十分", "挺"), ("十分", "挺"), ("较为", "比较"),
    ("是否", "是不是"), ("如何", "怎么"), ("为何", "为什么"),
    ("以及", "和"), ("等等", "什么的"), ("诸如", "比如"),
    ("综上所述", "总之"), ("总体而言", "总的来说"),
]
# 念不出来的符号
DROP_CHARS = "—─-…~·「」『』《》【】（）()\"'“”‘’"
# 数字读法（先把常见单位前的阿拉伯数字转成中文读法）
NUM_READ = {"0": "零", "1": "一", "2": "二", "3": "三", "4": "四",
            "5": "五", "6": "六", "7": "七", "8": "八", "9": "九"}

# 句末 → 停顿时长（毫秒）
PAUSE_MS = {"。": 380, "！": 380, "？": 380, "!": 380, "?": 380,
            "…": 520, "；": 260, ";": 260, "，": 170, ",": 170,
            "、": 130, ":": 200, "：": 200, "": 300}


# 新语音：CosyVoice3 说话 + RVC 换声（qq/启动新语音.bat 起在 9882）
COSY_URL = "http://127.0.0.1:9882/tts"
COSY_TIMEOUT = 240
# 情绪 → CosyVoice 指令（越短越好：v2 的指令会作为提示文本，太长容易漏到正文里）
MOOD_INSTRUCT = {
    "cold": "用冷淡的语气说",
    "serious": "用平静的语气说",
    "question": "用疑问的语气说",
    "warm": "用温柔的语气说",
    "bright": "用轻快的语气说",
    "calm": "",
}

# 模型自己在回复末尾标的语气（[[tone:xxx]]），比按文本猜准
TONE_INSTRUCT = {
    "sarcastic": "用嘲讽的语气说",
    "coquettish": "用撒娇的语气说",
    "tired": "用疲惫的语气说",
    "excited": "用兴奋的语气说",
    "gentle": "用温柔的语气说",
    "annoyed": "用不耐烦的语气说",
    "serious": "用平静的语气说",
    "calm": "",
}
# 语气 → GSVI 参考桶（没有指令能力，只能换参考）
TONE_TO_MOOD = {
    "sarcastic": "cold", "annoyed": "cold", "tired": "cold",
    "coquettish": "warm", "gentle": "warm",
    "excited": "bright", "serious": "serious", "calm": "calm",
}
TONE_RE = re.compile(r"\[\[\s*tone\s*[:：]\s*([a-zA-Z_]+)\s*\]\]", re.I)
TONE_HINT = (
    "\n\n【语气标记】回复的最后另起一行，写 [[tone:xxx]]，xxx 只能是："
    "calm / sarcastic / coquettish / tired / excited / gentle / annoyed / serious。"
    "这一行只是内部标记，不会发给对方，不要解释、不要写在正文里。"
)
REF_DIR = Path(r"C:\Users\86178\Documents\deepseek-harness\default-workspace\DaFeiYu\qq\voice_refs")
LIB_DIR = REF_DIR / "lib"
MANIFEST = LIB_DIR / "manifest.json"
PROMPT_LANG = "zh"
TEXT_LANG = "zh"

# 语音模式：always（每条都发语音）/ keyword（只在她被要求时说）/ off
PLUGIN_DATA = Path(get_astrbot_data_path()) / "plugin_data" / "dafeiyu_voice"
MODE_FILE = PLUGIN_DATA / "mode.json"
# 语气记录写进记忆库，供心情/日记读取
MEMORY_DB = Path(__file__).resolve().parents[4].parent / "self" / "memory" / "memory.db"


def log_tone(tone: str, text: str) -> None:
    """记一条语气：时间 / 语气 / 那句话的前 60 字。"""
    if not tone:
        return
    try:
        import sqlite3

        MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(MEMORY_DB, timeout=10) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS tone_log ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,"
                " tone TEXT NOT NULL, text TEXT NOT NULL DEFAULT '')")
            conn.execute("INSERT INTO tone_log(ts, tone, text) VALUES (?,?,?)",
                         (time.time(), tone, (text or "")[:60]))
            conn.execute("DELETE FROM tone_log WHERE id <= (SELECT MAX(id) - 500 FROM tone_log)")
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[dafeiyu_voice] 记语气失败: {exc}")


def voice_config() -> dict:
    try:
        if MODE_FILE.exists():
            return json.loads(MODE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    return {}


def voice_mode() -> str:
    return str(voice_config().get("mode", "sometimes"))


def decide_speak(event: AstrMessageEvent) -> bool:
    """决定这一条要不要转语音；和 dafeiyu_human 共用 event 上的标记。"""
    flag = getattr(event, "_dafeiyu_speak", None)
    if flag is not None:
        return bool(flag)
    cfg = voice_config()
    mode = str(cfg.get("mode", "sometimes"))
    if mode == "off":
        return False
    if mode == "always":
        return True
    if mode == "keyword":
        return any(k in incoming_text(event) for k in KEYWORDS)
    if mode == "sometimes":
        try:
            return random.random() < float(cfg.get("probability", 0.15))
        except (TypeError, ValueError):
            return random.random() < 0.15
    return False

# 兜底参考（库没建起来时用）
FALLBACK = ("refC.wav", "用双手的起落去掌控乐曲的间距、力度的平衡，将音符转为我想要的声音。")

# 情绪 → (语速, 温度)
TUNING = {
    "bright": (1.04, 0.95),
    "warm": (0.95, 0.92),
    "question": (1.0, 0.92),
    "serious": (0.98, 0.92),
    "cold": (0.95, 0.9),
    "calm": (1.0, 0.92),
}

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


MOOD_WORDS = {
    "bright": ("哈哈", "嘿嘿", "好耶", "开心", "喜欢", "真的吗", "太好了", "嗯哼", "!!"),
    "warm": ("别怕", "没事", "陪着", "乖", "过来", "靠", "想你", "晚安", "早点睡", "小心"),
    "cold": ("随便", "无所谓", "不想", "懒得", "算了"),
}


def pick_mood(text: str) -> str:
    for w in MOOD_WORDS["bright"]:
        if w in text:
            return "bright"
    for w in MOOD_WORDS["warm"]:
        if w in text:
            return "warm"
    for w in MOOD_WORDS["cold"]:
        if w in text:
            return "cold"
    if "？" in text or "?" in text or "吗" in text:
        return "question"
    return "calm"


MOOD_TO_BUCKET = {"bright": "bright", "warm": "warm", "cold": "cold",
                  "question": "calm", "calm": "calm", "serious": "serious"}

# 模型不标 [[tone:xxx]] 时的兜底：按明显的语气词/句式猜
TONE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("sarcastic", ("哼", "呵", "啧", "想得美", "可真厉害", "哦，是嘛", "随便你")),
    ("annoyed", ("喂", "快点", "说了几遍", "别闹", "烦不烦", "又来了")),
    ("tired", ("累", "困", "不想动", "没力气", "撑不住", "算了")),
    ("excited", ("太好了", "哈哈", "哇", "耶", "真的吗", "太棒")),
    ("coquettish", ("嘛", "人家", "抱抱", "亲亲", "好不好")),
    ("gentle", ("乖", "听话", "别怕", "晚安", "早点休息", "好好休息")),
]


def infer_tone(text: str) -> str:
    """没有模型标注时，按关键词粗略猜一个语气；猜不到返回空串。"""
    t = text or ""
    for tone, words in TONE_RULES:
        if any(w in t for w in words):
            return tone
    return ""


# /试听 用的中文别名
TONE_ALIAS = {
    "嘲讽": "sarcastic", "阴阳": "sarcastic",
    "不耐烦": "annoyed", "烦躁": "annoyed",
    "疲惫": "tired", "累": "tired",
    "兴奋": "excited", "开心": "excited",
    "撒娇": "coquettish", "甜": "coquettish",
    "温柔": "gentle", "轻声": "gentle",
}

_lib_cache: list[dict] | None = None


def load_lib() -> list[dict]:
    global _lib_cache
    if _lib_cache is not None:
        return _lib_cache
    clips: list[dict] = []
    try:
        if MANIFEST.exists():
            for item in json.loads(MANIFEST.read_text(encoding="utf-8")):
                wav = LIB_DIR / item["file"]
                text = (item.get("text_medium") or item.get("text") or "").strip()
                if wav.exists() and text and item.get("ok", True):
                    clips.append({"file": wav, "text": text, "emotion": item.get("emotion", "calm")})
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[dafeiyu_voice] 参考库读取失败: {exc}")
    _lib_cache = clips
    return clips


def _read_number(s: str) -> str:
    if len(s) == 1:
        return NUM_READ[s]
    if len(s) == 2:
        tens, ones = int(s[0]), int(s[1])
        head = "十" if tens == 1 else NUM_READ[str(tens)] + "十"
        return head + ("" if ones == 0 else NUM_READ[str(ones)])
    return "".join(NUM_READ[c] for c in s)


# ---------------------------------------------------------------- 以下 4 个函数
# speechify / split_segments / assemble / postprocess 是 GPT-SoVITS 时代的文本与音频
# 加工流水线。2026-10-26 去掉 GSVI 兜底后，主链路已经不再调用它们（CosyVoice 吃原文，
# 语气由参考音频决定），保留是因为以后若换回本地 TTS 或要做离线试听，这套还能直接用。
def speechify(text: str) -> str:
    """A. 把书面语改成人话：换词、数字读法、去念不出的符号、偶尔加语气词。

    只给 GSVI 用：GSVI 的语气全靠参考，需要这些“口头化”处理。
    CosyVoice 会自己组织语气，用 clean_tts_text 保原文。
    """
    t = (text or "").strip()
    if not t:
        return t
    for a, b in SPOKEN_MAP:
        t = t.replace(a, b)
    t = re.sub(r"\d+", lambda m: _read_number(m.group()), t)
    t = "".join(ch for ch in t if ch not in DROP_CHARS)
    t = re.sub(r"\.{2,}", "", t)
    t = re.sub(r"[，,]{2,}", "，", t)
    t = re.sub(r"\s+", " ", t).strip()
    if t and random.random() < 0.25 and not re.match(r"^(嗯|啊|欸|哦|唉|那个)", t):
        t = random.choice(["嗯，", "啊，", "那个，", "哎，"]) + t
    return t


def clean_tts_text(text: str) -> str:
    """给 CosyVoice 用：只清掉念不出来的东西，不改词、不加语气词。"""
    t = (text or "").strip()
    if not t:
        return t
    t = re.sub(r"https?://\S+", "", t)                      # 链接
    t = re.sub(r"\[[^\]]{0,30}\]\([^)]*\)", "", t)           # markdown 链接
    t = re.sub(r"\[[^\]]{0,30}\]", "", t)                    # [图片]/[CQ:...]
    t = re.sub(r"[*_`#>|]+", "", t)                          # markdown 符号
    t = "".join(ch for ch in t if ch not in DROP_CHARS)      # 表情符号
    t = re.sub(r"\s+", " ", t).strip()
    return t


def split_segments(text: str, min_len: int = 6) -> list[tuple[str, int]]:
    """B. 按标点切段，并给每段配一个停顿时长。"""
    parts = re.split(r"([。！？!?…；;，,、：:])", text)
    out: list[tuple[str, int]] = []
    buf = ""
    for p in parts:
        if not p:
            continue
        if p in PAUSE_MS:
            seg = buf.strip()
            if seg:
                if out and len(seg) < min_len:
                    out[-1] = (out[-1][0] + "，" + seg, PAUSE_MS[p])
                else:
                    out.append((seg, PAUSE_MS[p]))
            buf = ""
        else:
            buf += p
    if buf.strip():
        out.append((buf.strip(), PAUSE_MS[""]))
    return out


def _wav_to_array(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data), "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch == 2:
        x = x.reshape(-1, 2).mean(axis=1)
    return x, sr


def _array_to_wav(x: np.ndarray, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.clip(x, -32767, 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def assemble(chunks: list[bytes], pauses: list[int]) -> bytes:
    """B. 把分段音频按停顿拼起来。"""
    arrays: list[np.ndarray] = []
    sr = 32000
    for i, data in enumerate(chunks):
        x, sr = _wav_to_array(data)
        arrays.append(x)
        if i < len(pauses):
            arrays.append(np.zeros(int(sr * pauses[i] / 1000.0), dtype=np.float32))
    if not arrays:
        return b""
    return _array_to_wav(np.concatenate(arrays), sr)


def postprocess(wav: bytes) -> bytes:
    """C. 首尾淡入淡出 + 句尾降调 + 极轻底噪 + 归一化。"""
    try:
        x, sr = _wav_to_array(wav)
    except Exception:  # noqa: BLE001
        return wav
    if len(x) < sr // 4:
        return wav
    n = len(x)
    # 淡入 80ms / 淡出 120ms
    fi, fo = int(sr * 0.08), int(sr * 0.12)
    x[:fi] *= np.linspace(0.0, 1.0, fi)
    x[-fo:] *= np.linspace(1.0, 0.0, fo)
    # 句尾降调（最后 35% 音量线性降到 0.93）
    start = int(n * 0.65)
    x[start:] *= np.linspace(1.0, 0.93, n - start)
    # 极轻底噪（-60dB 左右），去掉"真空感"
    x += np.random.normal(0, 20, size=n).astype(np.float32)
    # 归一化到 -1.5dB
    peak = float(np.max(np.abs(x))) or 1.0
    x *= (32767 * 0.85) / peak
    return _array_to_wav(x, sr)


def pick_ref(mood: str) -> tuple[Path, str, float, float]:
    clips = load_lib()
    if not clips:
        return REF_DIR / FALLBACK[0], FALLBACK[1], 1.0, 1.0
    bucket = MOOD_TO_BUCKET.get(mood, "calm")
    pool = [c for c in clips if c["emotion"] == bucket]
    if not pool:
        pool = [c for c in clips if c["emotion"] == "calm"] or clips
    chosen = random.choice(pool)
    speed, temp = TUNING.get(mood, (1.0, 1.0))
    return chosen["file"], chosen["text"], speed, temp


class VoiceOnDemand(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}

    async def _synth_cosyvoice(self, text: str, mood: str, tone: str = "") -> str | None:
        """新后端：CosyVoice3 出语气，RVC 换成弗洛洛音色（服务在 9882）。"""
        if self.config.get("use_cosyvoice") is False:
            return None
        if time.time() < getattr(self, "_cosy_down_until", 0):
            return None
        # 关键：CosyVoice 吃原文，不做口语化改写（否则会念成另一句话）
        spoken = clean_tts_text(text) or text
        # 语气开关：instruct = 用指令（偶尔会把指令念出来）；off = 只靠参考（稳）
        tone_mode = str(self.config.get("cosy_tone_mode", "instruct")).lower()
        instruct = ""
        if tone_mode == "instruct":
            instruct = TONE_INSTRUCT.get(tone or "", "") or MOOD_INSTRUCT.get(mood, "")
        payload = {"text": spoken, "instruct": instruct, "rvc": True, "pitch": 0}
        try:
            timeout = aiohttp.ClientTimeout(total=COSY_TIMEOUT)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(COSY_URL, json=payload) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        logger.warning(f"[dafeiyu_voice] CosyVoice {resp.status}: {body[:120]}")
                        self._cosy_down_until = time.time() + 120
                        return None
                    wav = await resp.read()
        except Exception as exc:  # noqa: BLE001
            logger.info(f"[dafeiyu_voice] CosyVoice 不可用（{exc}），退回 GSVI")
            self._cosy_down_until = time.time() + 120
            return None
        if len(wav) < 12000:  # 0.1 秒废音大约 4KB
            logger.warning("[dafeiyu_voice] CosyVoice 返回太短，丢弃")
            return None
        path = (Path(get_astrbot_temp_path())
                / f"dafeiyu_cosy_{mood}_{int(time.time() * 1000)}.wav")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wav)
        logger.info(f"[dafeiyu_voice] CosyVoice+RVC 合成（{mood}）: {path.name}")
        return str(path)

    async def _synth_gsvi(self, text: str, mood: str | None = None,
                          tone: str = "") -> str | None:
        """先用 CosyVoice2+RVC 合成；失败返回 None，由 AstrBot 退回 Edge TTS。

        名字里的 gsvi 是历史遗留：原来这里还有一条 GPT-SoVITS（9880）的兜底链路，
        2026-10-26 删掉 qq/gsvi 之后它已经不可能成功，
        只会让「CosyVoice 挂了」的回复白白多等 120 秒才降级。
        """
        tone = tone or infer_tone(text)          # 模型没标就按词猜一个
        if tone and tone in TONE_TO_MOOD and not mood:
            mood = TONE_TO_MOOD[tone]
        mood = mood or pick_mood(text)
        cosy = await self._synth_cosyvoice(text, mood, tone)
        if cosy:
            return cosy
        logger.info("[dafeiyu_voice] CosyVoice 不可用，交给 AstrBot 的 Edge TTS")
        return None

    async def _synth_fallback(self, event: AstrMessageEvent, text: str) -> str | None:
        provider = await self.context.get_using_tts_provider_async(event.unified_msg_origin)
        if not provider:
            return None
        for attempt in range(2):
            try:
                audio = await provider.get_audio(text)
                if audio:
                    return audio
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[dafeiyu_voice] 备用 TTS 第 {attempt + 1} 次失败: {exc}")
                await asyncio.sleep(0.8)
        return None

    @staticmethod
    def _suspect(path: str, text: str) -> bool:
        """判断合成结果是否异常：过短（塌掉）或过长（把参考文本念出来）。"""
        try:
            size = Path(path).stat().st_size
        except OSError:
            return True
        secs = max(0.0, (size - 44) / 64000.0)
        expected = max(1.5, len(text) * 0.22)
        return secs < 0.8 or secs > expected * 2.6 + 2.0

    @filter.llm_tool(name="say_voice")
    async def say_voice(self, event: AstrMessageEvent, text: str):
        """用你自己的声音（弗洛洛音色）说一句话，发成语音。

        想发语音就用这个工具，**不要自己写 python、不要调 edge_tts**，
        也不要用别的办法伪造录音。

        Args:
            text(string): 要说的话，一到两句话，不要超过 80 字
        """
        text = (text or "").strip()[:120]
        text, tone = self._strip_tone(text)
        tone = tone or (event.get_extra("tone") or "")
        if not text:
            yield event.plain_result("要说什么？")
            return
        if tone:
            log_tone(tone, text)
        audio = await self._synth_gsvi(text, tone=tone)
        used = "florlo"
        if audio and self._suspect(audio, text):
            audio = await self._synth_gsvi(text, mood="calm")
        if not audio:
            audio = await self._synth_fallback(event, text)
            used = "edge"
        if not audio:
            yield event.plain_result("这会儿嗓子里没声音，我说文字吧：" + text)
            return
        logger.info(f"[dafeiyu_voice] say_voice 使用 {used}: {audio}")
        yield event.chain_result([Record(file=audio, url=audio, text=text)])

    @filter.command("试听")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def audition(self, event: AstrMessageEvent):
        """立刻合成一句给你听：/试听、/试听 warm、/试听 嘲讽"""
        text = re.sub(r"^/?试听\s*", "", event.message_str or "").strip()
        tone = TONE_ALIAS.get(text, "")
        mood = text if text in TUNING else None
        if tone:
            samples = {
                "sarcastic": "哦，那你可真厉害，我可真佩服你。",
                "annoyed": "喂，说了多少遍了，你怎么又来了。",
                "tired": "算了，今天好累，不想动了。",
                "excited": "太好了！你终于回来了，我等你好久。",
                "coquettish": "嘛，人家就是想让你多陪我一会儿。",
                "gentle": "乖，听话，早点休息，别熬夜了。",
            }
            sample = samples.get(tone, "这是一句试听。")
        else:
            sample = ("换一句试试，这句应该是弗洛洛的声音。" if mood is None
                      else f"这是 {mood} 情绪的试听。")
        audio = await self._synth_gsvi(sample, mood=mood, tone=tone)
        name = "florlo" if audio else ""
        if not audio:
            audio = await self._synth_fallback(event, sample)
            name = "edge" if audio else ""
        if not audio:
            yield event.plain_result("两路 TTS 都没出声。")
            return
        logger.info(f"[dafeiyu_voice] 试听使用 {name}（tone={tone or '-'}）: {audio}")
        yield event.chain_result([Record(file=audio, url=audio, text=sample)])

    @filter.on_llm_request()
    async def inject_tone_hint(self, event: AstrMessageEvent, req) -> None:
        """让模型在回复末尾标一个语气，后面合成时用它选 instruct。"""
        try:
            req.system_prompt = (req.system_prompt or "") + TONE_HINT
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[dafeiyu_voice] 注入语气提示失败: {exc}")

    @staticmethod
    def _strip_tone(text: str) -> tuple[str, str]:
        tone = ""
        m = TONE_RE.search(text or "")
        if m:
            tone = m.group(1).lower()
        return TONE_RE.sub("", text or "").strip(), tone

    @filter.on_decorating_result()
    async def on_decorating(self, event: AstrMessageEvent) -> None:
        try:
            result = event.get_result()
            tone = ""
            if result and result.chain:
                # 先把 [[tone:xxx]] 从正文里摘掉，免得漏出去
                for comp in result.chain:
                    if isinstance(comp, Plain) and comp.text:
                        cleaned, found = self._strip_tone(comp.text)
                        if found and not tone:
                            tone = found
                        comp.text = cleaned
                if tone:
                    try:
                        event.set_extra("tone", tone)
                    except Exception:  # noqa: BLE001
                        pass
            if not decide_speak(event):
                return
            if time.time() < getattr(self, "_gsvi_down_until", 0):
                return  # 刚才连不上，先安静 60 秒，别让每条都卡住
            if not result or not result.chain:
                return
            texts = [c.text for c in result.chain if isinstance(c, Plain) and c.text.strip()]
            if not texts:
                return
            text = "".join(texts).strip()[:200]
            tone = tone or (event.get_extra("tone") or "")
            if tone:
                log_tone(tone, text)

            audio = await self._synth_gsvi(text, tone=tone)
            # 两个坏情况都要兜住：输出过短（模型塌）或过长（把参考文本一起念出来了）
            if audio and self._suspect(audio, text):
                logger.info("[dafeiyu_voice] 输出异常，换 calm 参考+保守参数重试")
                try:
                    Path(audio).unlink(missing_ok=True)
                except OSError:
                    pass
                audio = await self._synth_gsvi(text, mood="calm")
                if audio and self._suspect(audio, text):
                    logger.warning("[dafeiyu_voice] 仍然异常，本次不发语音")
                    try:
                        Path(audio).unlink(missing_ok=True)
                    except OSError:
                        pass
                    audio = None
            used = "florlo" if audio else ""
            if not audio:
                audio = await self._synth_fallback(event, text)
                used = "edge" if audio else ""
            if not audio:
                logger.error("[dafeiyu_voice] 两路 TTS 都失败，本次只发文字")
                return

            # 语音已经把她要说的话念出来了，就不重复发文字（除非文字更长/不同）
            result.chain = [Record(file=audio, url=audio, text=text)]
            logger.info(f"[dafeiyu_voice] 已用语音替代文字({used}): {audio}")
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[dafeiyu_voice] 语音生成失败，降级为文字: {exc}")
