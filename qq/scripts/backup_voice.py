"""把她的声音（克隆音色的最小可重建集）备份出来。

备份内容：
- gsvi/ref/                     情绪参考音频库（自己攒的，不可重建）★ 最重要
- GPT_SoVITS/configs/tts_infer.yaml  （v4 配置）
- dafeiyu_voice 插件 + mode.json
- MANIFEST.json                 模型文件清单 + 官方下载来源

    python scripts/backup_voice.py            # 备份
    python scripts/backup_voice.py --list     # 只列清单
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "gsvi" / "ref"
GSVI = ROOT / "gsvi" / "GPT-SoVITS-main"
YAML = GSVI / "GPT_SoVITS" / "configs" / "tts_infer.yaml"
VOICE_PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice"
MODE_JSON = ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_voice" / "mode.json"
BACKUP_ROOT = ROOT / "backups"

MODELS = [
    ("s1v3.ckpt", "GPT_SoVITS/pretrained_models/s1v3.ckpt",
     "GPT-SoVITS v2/v3/v4 通用的 SoVITS-BERT 主体（148MB）"),
    ("s2Gv4.pth", "GPT_SoVITS/pretrained_models/gsv-v4-pretrained/s2Gv4.pth",
     "v4 声码器/生成器（约 733MB）"),
]


def human(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB"


def collect_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main(list_only: bool = False) -> int:
    stamp = time.strftime("%Y%m%d")
    target = BACKUP_ROOT / f"voice-{stamp}"
    print("声音备份清单：")
    total = 0
    for name, rel, desc in MODELS:
        p = GSVI / rel
        size = p.stat().st_size if p.exists() else 0
        total += size
        print(f"  [模型] {name:12s} {human(size) if size else '缺失':>10s}  {desc}")

    ref_size = collect_size(REF) if REF.exists() else 0
    total += ref_size
    print(f"  [参考] gsvi/ref        {human(ref_size):>10s}  情绪参考音频库（{len(list(REF.glob('*')))} 项）")
    for extra in (YAML, MODE_JSON, VOICE_PLUGIN):
        if extra.exists():
            s = collect_size(extra)
            total += s
            print(f"  [配置] {extra.relative_to(ROOT)}  {human(s):>10s}")
    print(f"  ---- 合计约 {human(total)}")

    if list_only:
        return 0

    target.mkdir(parents=True, exist_ok=True)
    if REF.exists():
        dst = target / "ref"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(REF, dst)
        print(f"已复制参考音频 → {dst}")

    cfg_dir = target / "config"
    cfg_dir.mkdir(exist_ok=True)
    if YAML.exists():
        shutil.copy2(YAML, cfg_dir / "tts_infer.yaml")
    if MODE_JSON.exists():
        shutil.copy2(MODE_JSON, cfg_dir / "mode.json")
    if VOICE_PLUGIN.exists():
        shutil.copytree(VOICE_PLUGIN, target / "dafeiyu_voice", dirs_exist_ok=True)
    print(f"已复制配置和插件 → {target}")

    manifest = {
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "voice": "弗洛洛音色（GPT-SoVITS v4 zero-shot）",
        "models": [
            {"name": n, "path": rel, "size_mb": round((GSVI / rel).stat().st_size / 1048576, 1)
             if (GSVI / rel).exists() else None, "desc": d}
            for n, rel, d in MODELS
        ],
        "ref_lib": {"path": "ref/", "files": len(list(REF.glob('*'))) if REF.exists() else 0,
                    "note": "情绪参考库，零样本克隆的输入；丢了要重新录/剪"},
        "config": {"tts_infer.yaml": "custom 段：version=v4, s1v3.ckpt + s2Gv4.pth, device=cuda"},
        "restore": [
            "1) 把 ref/ 放回 qq/gsvi/ref/",
            "2) 按 models[].path 放回 qq/gsvi/GPT-SoVITS-main/ 下",
            "3) 把 config/tts_infer.yaml 放回 GPT_SoVITS/configs/",
            "4) 把 dafeiyu_voice/ 放回 astrbot/data/plugins/，mode.json 放回 plugin_data/dafeiyu_voice/",
            "5) 重启 AstrBot，发「发语音」试一条",
        ],
        "download_hint": "s2Gv4.pth 可从 ModelScope / HF 的 GPT-SoVITS 预训练目录重新下载",
    }
    (target / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n清单已写：{target / 'MANIFEST.json'}")
    print(f"备份目录：{target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--list" in sys.argv))
