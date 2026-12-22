"""大肥鱼新语音服务：CosyVoice3 说话 + RVC 换成弗洛洛音色。

启动：python qq/scripts/voice_service.py --port 9882
接口：
  GET  /health
  POST /tts   {"text": "...", "instruct": "...", "pitch": 0, "rvc": true}
              → 返回 audio/wav
"""
from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from fastapi import FastAPI, Request, Response
import uvicorn

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
CV = ROOT / "qq" / "cosyvoice"
REPO = CV / "repo"
MODEL = CV / "models" / "CosyVoice2-0.5B"
REF = ROOT / "qq" / "voice_refs" / "lib" / "rd_012.wav"
# 文本正则化（wetext）要下小模型，缓存放工作区，别写到用户目录
import os as _os

_os.environ.setdefault("MODELSCOPE_CACHE", str(CV / ".modelscope"))
_os.environ.setdefault("MODELSCOPE_HOME", str(CV / ".modelscope"))
_os.environ.setdefault("HF_HOME", str(CV / ".hf"))
RVC_PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
RVC_CONVERT = ROOT / "qq" / "scripts" / "rvc_convert.py"
TMP = CV / "tmp"
# CosyVoice2 的提示文本就是原文，**不能**加 "You are a helpful assistant." 前缀，
# 否则模型会把这段前缀当正文念出来（v3 才需要那个前缀）。
PREFIX = ""
REF_TEXT = "而现在的我，也拥有足够的筹码。"


def _prompt(text: str) -> str:
    """按当前模型拼提示文本。"""
    return f"{PREFIX} {text}".strip() if PREFIX else text


_state: dict = {"model": None, "ready": False, "load_seconds": 0.0}


def load_model(fp16: bool = False, model_dir: str | None = None) -> None:
    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    import torch

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = True
    from cosyvoice.cli.cosyvoice import AutoModel

    t0 = time.time()
    _state["model"] = AutoModel(model_dir=str(model_dir or MODEL), fp16=fp16)
    # 头一两次推理会吐很短的废音，用长度合适的句子热两遍
    for _ in range(2):
        list(_state["model"].inference_zero_shot(
            "你好呀，今天过得怎么样？", _prompt(REF_TEXT), str(REF), stream=False))
    # 加载完把 CPU/显存碎片放掉，给 RVC worker 腾地方
    import gc

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    _state["ready"] = True
    _state["load_seconds"] = time.time() - t0
    print(f"[voice] 模型就绪，用时 {_state['load_seconds']:.1f}s", flush=True)
    # 提前把 RVC worker 拉起来：不占首句时间，也不会在用户说话时才抢内存
    try:
        _state["rvc"] = _start_rvc_worker()
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] RVC worker 预启动失败（不影响说话）: {str(exc)[:200]}", flush=True)


CLAUSE_RE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
MAX_CLAUSE = 26          # 单次合成的最大字数
GAP_SECONDS = 0.16       # 句间小停顿
# 没有语气指令时走 zero_shot（不传指令，模型就不会把指令念出来）


def _split_clauses(text: str) -> list[str]:
    if len(text) <= 22:          # 短句不切，减少拼接点（拼接点最容易出杂音）
        return [text]
    """只在句末标点处切（逗号不切），过短的合并，避免每个小短句都重开一次。"""
    parts = [p.strip() for p in CLAUSE_RE.findall(text) if p.strip()]
    out: list[str] = []
    buf = ""
    for p in parts:
        if buf and len(buf) + len(p) > MAX_CLAUSE:
            out.append(buf)
            buf = p
        else:
            buf += p
    if buf:
        out.append(buf)
    return out or [text]


LEAK_THRESHOLD = 4.5         # DTW 每帧平均代价：<4.5 认为“开头在念指令”（待校准）
_SCORE_LOG = CV / "tmp" / "leak_scores.log"
_TEMPLATES: dict[tuple[str, str], object] = {}


def _mfcc_cmvn(y, sr: int):
    """MFCC + 倒谱均值方差归一化，减少音量和音色差异的影响。"""
    import librosa
    import numpy as np

    mfcc = librosa.feature.mfcc(y=y.astype(np.float32), sr=sr, n_mfcc=20,
                                n_fft=512, hop_length=256)
    mean = mfcc.mean(axis=1, keepdims=True)
    std = mfcc.std(axis=1, keepdims=True) + 1e-6
    return (mfcc - mean) / std


def _instr_template(instruct: str, ref: str, ref_text: str):
    """把指令本身合成一遍，存成模板（每个指令只做一次）。"""
    key = (instruct, ref)
    if key in _TEMPLATES:
        return _TEMPLATES[key]
    import numpy as np
    import torch

    m = _state["model"]
    try:
        gen = m.inference_zero_shot(instruct, _prompt(ref_text), ref, stream=False)
        chunks = [j["tts_speech"] for j in gen]
        audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
        y = audio.squeeze(0).float().cpu().numpy()
        _TEMPLATES[key] = _mfcc_cmvn(y, m.sample_rate)
        print(f"[voice] 指令模板已生成：「{instruct}」{len(y) / m.sample_rate:.2f}s", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] 指令模板生成失败: {str(exc)[:120]}", flush=True)
        _TEMPLATES[key] = None
    return _TEMPLATES[key]


def _leak_score(audio, instruct: str, ref: str, ref_text: str) -> float:
    """开头一段和“指令模板”的相似度（越小越像）。

    用 DTW 的累积代价矩阵 D，而不是路径 wp：
    取模板最后一行（模板末尾对齐）里的最小代价，再按帧数归一化。
    """
    import librosa

    tpl = _instr_template(instruct, ref, ref_text)
    if tpl is None:
        return 999.0
    m = _state["model"]
    y = audio.squeeze(0).float().cpu().numpy()
    head = y[: int(2.8 * m.sample_rate)]
    if len(head) < int(0.4 * m.sample_rate):
        return 999.0
    feat = _mfcc_cmvn(head, m.sample_rate)
    try:
        D, _wp = librosa.sequence.dtw(X=tpl, Y=feat, subseq=True,
                                      metric="euclidean")
        best = float(D[-1, :].min()) / max(1, tpl.shape[1])
        return best
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] 相似度计算失败: {str(exc)[:120]}", flush=True)
        return 999.0


def _log_score(text: str, instruct: str, score: float, leaked: bool,
               dur: float = 0.0, expect: float = 0.0) -> None:
    try:
        _SCORE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with _SCORE_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')}\t{score:.1f}\t"
                    f"{'LEAK' if leaked else 'ok'}\t{dur:.2f}/{expect:.2f}s"
                    f"\t{instruct}\t{text[:30]}\n")
    except OSError:
        pass


def _synth_once(text: str, instruct: str, ref: str, ref_text: str, speed: float):
    """合成一小句：先带指令，判定“念了指令”就立刻退回无指令重来。"""
    import torch

    m = _state["model"]
    # 中文正常语速约 2.8 字/秒；窗口收窄到 0.65–1.28，多念一句指令就会超上限
    expect = len(text) / 2.8
    # 指令本身念出来大约要这么多秒
    instr_extra = len(instruct) / 2.8 if instruct else 0.0
    lo, hi = expect * 0.65, expect * 1.28
    best, best_dur, best_gap = None, 0.0, 1e9
    for attempt in range(3):
        use_instruct = bool(instruct) and attempt < 2
        try:
            if use_instruct:
                # 指令末尾加结束标记：让模型知道“这是要求，不是正文”
                # （tokenizer 已允许 special token，标记本身不会被念出来）
                prompt_instr = _prompt(instruct) + "<|endofprompt|>"
                gen = m.inference_instruct2(text, prompt_instr, ref,
                                            stream=False, speed=speed)
            else:
                gen = m.inference_zero_shot(text, _prompt(ref_text), ref,
                                            stream=False, speed=speed)
            chunks = [j["tts_speech"] for j in gen]
            audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
        except Exception as exc:  # noqa: BLE001
            print(f"[voice] 「{text[:12]}」合成异常: {str(exc)[:120]}", flush=True)
            continue
        dur = audio.shape[-1] / m.sample_rate
        score = 999.0
        if use_instruct:
            # 用“指令模板”比对开头：念快念慢都能抓出来
            score = _leak_score(audio, instruct, ref, ref_text)
        leaked = use_instruct and (score < LEAK_THRESHOLD
                                   or dur > expect + instr_extra * 0.55)
        _log_score(text, instruct, score, leaked, dur, expect)
        if use_instruct:
            print(f"[voice] 指令相似度 {score:.1f}（阈值 {LEAK_THRESHOLD:.0f}）"
                  f"｜{dur:.2f}s / 预期 {expect:.2f}s", flush=True)
        if not leaked and lo <= dur <= hi:
            return audio, dur
        if leaked:
            print(f"[voice] 「{text[:12]}」疑似念了指令（相似度 {score:.1f}），"
                  f"改无指令重来", flush=True)
            break            # 直接换成无指令路径
        print(f"[voice] 「{text[:12]}」{dur:.2f}s 偏离预期 {expect:.2f}s，重试", flush=True)
        gap = abs(dur - expect)
        if gap < best_gap:
            best, best_dur, best_gap = audio, dur, gap
    # 带指令那次没通过，用无指令再合成一次
    if instruct and best is None:
        try:
            gen = m.inference_zero_shot(text, _prompt(ref_text), ref,
                                        stream=False, speed=speed)
            chunks = [j["tts_speech"] for j in gen]
            audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
            return audio, audio.shape[-1] / m.sample_rate
        except Exception as exc:  # noqa: BLE001
            print(f"[voice] 兜底合成失败: {str(exc)[:120]}", flush=True)
    return best, best_dur


def _snap_zero(y, idx: int, sr: int, span: float = 0.008):
    """把切点挪到最近的过零点，避免直接切断波形产生“嘟”的爆音。"""
    import numpy as np

    end = min(len(y), idx + int(span * sr))
    if end <= idx + 1:
        return idx
    seg = y[idx:end]
    sign = np.signbit(seg)
    cross = np.where(sign[1:] != sign[:-1])[0]
    return int(idx + cross[0] + 1) if len(cross) else idx


def _fade(y, sr: int, fade_in: float = 0.010, fade_out: float = 0.015):
    """首尾各加一个很短的淡入淡出，消除拼接/切断的爆音。"""
    import numpy as np

    y = y.astype(np.float32, copy=True)
    n_in = min(len(y), int(fade_in * sr))
    n_out = min(len(y), int(fade_out * sr))
    if n_in > 1:
        y[:n_in] *= np.linspace(0.0, 1.0, n_in, dtype=np.float32)
    if n_out > 1:
        y[-n_out:] *= np.linspace(1.0, 0.0, n_out, dtype=np.float32)
    return y


def _trim_onset(y, sr: int, max_trim: float = 0.5, ratio: float = 0.12):
    """去掉句首的换气/吸气声：裁开头一小段低能量部分，并对齐过零点。"""
    import numpy as np

    if len(y) == 0:
        return y
    win = max(1, int(sr * 0.01))
    env = np.convolve(np.abs(y), np.ones(win) / win, mode="same")
    peak = float(env.max())
    if peak <= 1e-6:
        return _fade(y, sr)
    limit = int(max_trim * sr)
    idx = int(np.argmax(env > peak * ratio))
    if 0 < idx <= limit:
        idx = _snap_zero(y, idx, sr)
        return _fade(y[idx:], sr)
    return _fade(y, sr)


def synth(text: str, instruct: str = "", ref: str = "", ref_text: str = "",
          speed: float = 1.0) -> bytes:
    """按短句逐段合成再拼接：长句一次生成容易跑词/时长乱跳。

    有 instruct 时用指令控制语气（v2 的 instruct2），没有时只靠参考音频。
    """
    import numpy as np
    import soundfile as sf
    import torch

    m = _state["model"]
    ref_path = ref or str(REF)
    prompt = ref_text or REF_TEXT
    if not Path(ref_path).exists():
        ref_path, prompt = str(REF), REF_TEXT
    clauses = _split_clauses(text)
    pieces = []
    gap = torch.zeros(1, int(m.sample_rate * GAP_SECONDS))
    for clause in clauses:
        audio, dur = _synth_once(clause, instruct, ref_path, prompt, speed)
        if audio is None:
            continue
        wave = np.asarray(audio.squeeze(0).float().cpu().numpy(), dtype=np.float32)
        wave = _trim_onset(wave, m.sample_rate)
        # 前面垫 20ms 静音：残余的起音爆点藏在静音里，听不到
        wave = np.concatenate([np.zeros(int(0.02 * m.sample_rate), dtype=np.float32), wave])
        pieces.append(torch.from_numpy(wave))
        print(f"[voice] 「{clause[:14]}」{len(wave) / m.sample_rate:.2f}s", flush=True)
        pieces.append(gap.squeeze(0))
    if not pieces:
        raise RuntimeError("所有短句都合成失败")
    audio = torch.cat(pieces, dim=0).unsqueeze(0)
    buf = io.BytesIO()
    sf.write(buf, audio.squeeze(0).float().cpu().numpy(), m.sample_rate, format="WAV")
    return buf.getvalue()


def _free_vram_mb() -> int:
    try:
        import torch

        if not torch.cuda.is_available():
            return 0
        free, _total = torch.cuda.mem_get_info()
        return int(free / 2**20)
    except Exception:  # noqa: BLE001
        return 0


def _start_rvc_worker() -> subprocess.Popen:
    """常驻 RVC 进程：只加载一次模型，之后逐句转换。

    显存不够时不再硬切 CPU（主机内存也吃紧，反而会崩），
    交给调用方决定：换声失败就返回未换声的音频。
    """
    import os

    env = dict(os.environ)
    free = _free_vram_mb()
    print(f"[voice] 启动 RVC worker（空闲显存 {free}MB）", flush=True)
    err_path = TMP / "rvc-worker.err"
    try:
        err_file = err_path.open("w", encoding="utf-8", errors="replace")
    except OSError:
        err_file = subprocess.DEVNULL
    worker = subprocess.Popen(
        [sys.executable, str(ROOT / "qq" / "scripts" / "rvc_worker.py")],
        cwd=str(ROOT), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=err_file, text=True, encoding="utf-8", errors="replace",
        bufsize=1)
    print(f"[voice] RVC worker stderr -> {err_path}", flush=True)
    assert worker.stdout is not None
    line = worker.stdout.readline()
    print(f"[voice] RVC worker: {line.strip()[:120]}", flush=True)
    return worker


def _kill_worker() -> None:
    worker = _state.get("rvc")
    _state["rvc"] = None
    if worker is not None:
        try:
            worker.kill()
        except Exception:  # noqa: BLE001
            pass


def _polish(wav_bytes: bytes) -> bytes:
    """最后一道：给成品加淡入淡出，消掉开头/结尾的“嘟”声和爆音。"""
    try:
        import io as _io

        import soundfile as sf

        data, sr = sf.read(_io.BytesIO(wav_bytes), dtype="float32", always_2d=True)
        mono = data.mean(axis=1)
        mono = _fade(mono, sr, fade_in=0.012, fade_out=0.020)
        buf = _io.BytesIO()
        sf.write(buf, mono, sr, subtype="PCM_16", format="WAV")
        return buf.getvalue()
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] 成品后处理失败（忽略）: {exc}", flush=True)
        return wav_bytes


def rvc(wav_bytes: bytes, pitch: int) -> bytes:
    TMP.mkdir(parents=True, exist_ok=True)
    stamp = f"{time.time():.6f}".replace(".", "")
    src = TMP / f"{stamp}-in.wav"
    dst = TMP / f"{stamp}-out.wav"
    # CosyVoice 出的是 24k，RVC 模型是 32k；先把采样率对齐，
    # 否则 RVC 会把时长短的当成 16k 处理，导致声音被拉长（听感就是“说错了”）
    try:
        import io as _io

        import librosa
        import numpy as np
        import soundfile as sf

        data, sr = sf.read(_io.BytesIO(wav_bytes), dtype="float32", always_2d=True)
        y = data.mean(axis=1)
        if sr != 32000:
            y = librosa.resample(y, orig_sr=sr, target_sr=32000)
        sf.write(str(src), y, 32000, subtype="PCM_16")
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] 采样率对齐失败，按原样送 RVC: {exc}", flush=True)
        src.write_bytes(wav_bytes)
    last = ""
    for attempt in range(2):
        worker = _state.get("rvc")
        if worker is None or worker.poll() is not None:
            _state["rvc"] = worker = _start_rvc_worker()
        try:
            assert worker.stdin is not None and worker.stdout is not None
            worker.stdin.write(json.dumps({"in": str(src), "out": str(dst),
                                           "pitch": pitch}) + "\n")
            worker.stdin.flush()
            reply = worker.stdout.readline()
        except OSError as exc:  # 管道断了 = worker 死了
            last = f"worker 挂了（{exc}）"
            _kill_worker()
            continue
        try:
            res = json.loads(reply or "{}")
        except json.JSONDecodeError:
            res = {"ok": False, "error": reply[:200]}
        if res.get("ok") and dst.exists():
            data = dst.read_bytes()
            for p in (src, dst):
                try:
                    p.unlink()
                except OSError:
                    pass
            return data
        last = res.get("error", "")
        print(f"[voice] RVC 第 {attempt + 1} 次失败: {last[:400]}", flush=True)
        _kill_worker()
    raise RuntimeError(f"RVC 两次都失败：{last[:200]}")


def serve(port: int, fp16: bool = False, model_dir: str | None = None) -> None:
    app = FastAPI(title="dafeiyu voice")

    @app.get("/health")
    def health():
        return {"ready": _state["ready"], "load_seconds": _state["load_seconds"],
                "model": _state.get("model_name") or MODEL.name}

    @app.post("/tts")
    async def tts(request: Request):
        if not _state["ready"]:
            return Response(content=b"model not ready", status_code=503)
        data = await request.json()
        text = (data.get("text") or "").strip()
        if not text:
            return Response(content=b"empty text", status_code=400)
        ref = (data.get("ref") or "").strip()
        ref_text = (data.get("ref_text") or "").strip()
        instruct = (data.get("instruct") or "").strip()
        pitch = int(data.get("pitch") or 0)
        use_rvc = bool(data.get("rvc", True))
        speed = float(data.get("speed") or 1.0)
        t0 = time.time()
        wav = synth(text, instruct, ref, ref_text, speed)
        t1 = time.time()
        rvc_failed = False
        if use_rvc:
            try:
                wav = rvc(wav, pitch)
                wav = _polish(wav)
            except Exception as exc:  # noqa: BLE001
                # 换声失败也要把声音发出去，只是音色没换
                rvc_failed = True
                print(f"[voice] 换声失败，返回未换声的音频: {str(exc)[:200]}", flush=True)
        t2 = time.time()
        print(f"[voice] {text[:20]} → tts {t1 - t0:.1f}s + rvc {t2 - t1:.1f}s"
              f"{'（换声失败）' if rvc_failed else ''}", flush=True)
        return Response(content=wav, media_type="audio/wav",
                        headers={"X-TTS-Seconds": f"{t1 - t0:.2f}",
                                 "X-RVC-Seconds": f"{t2 - t1:.2f}",
                                 "X-RVC-Failed": "1" if rvc_failed else "0"})

    print(f"[voice] 加载前空闲显存 {_free_vram_mb()}MB", flush=True)
    _state["model_name"] = Path(model_dir or MODEL).name
    try:
        load_model(fp16, model_dir)
    except Exception as exc:  # noqa: BLE001
        print("\n[voice] 模型加载失败：", str(exc)[:300], flush=True)
        print("[voice] 常见原因：显存不够。请把其它语音窗口（包括旧的 9882、"
              "「启动弗洛洛语音.bat」）全部关掉，再重新启动。", flush=True)
        raise
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9882)
    ap.add_argument("--fp16", action="store_true")
    ap.add_argument("--model", default="", help="模型目录，默认 CosyVoice2-0.5B")
    args = ap.parse_args(argv)
    serve(args.port, fp16=args.fp16, model_dir=args.model or None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
