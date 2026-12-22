# 弗洛洛微调 · 断点记录（2026-10-24 02:35 停止）

## 已完成

| 项目 | 位置 | 状态 |
| --- | --- | --- |
| 游戏语音原始包 | `cache/fururu_rar/弗洛洛/` | 399 个 wav |
| 归一化音频 | `cache/game_voice_pcm/` | 399 个 32k 单声道 |
| 清洗清单 | `cache/game_voice_clean.json` | 351 条（剔除老人/小孩/多人） |
| 转写结果 | `cache/game_voice_sv.jsonl` | 351 条（SenseVoice） |
| 校对后 CSV | `docs/game-voice-corrected.csv` | 千问修正 91 条 |
| 训练清单 | `cache/ft_dataset/list.txt` | 351 行 `路径|fururu|zh|文本` |
| 文本特征 | `GPT-SoVITS-main/logs/fururu/2-name2text.txt` | 351 行 |
| HuBERT | `.../logs/fururu/4-cnhubert/` | 351 个 |
| 32k 音频 | `.../logs/fururu/5-wav32k/` | 351 个 |
| 语义 token | `.../logs/fururu/6-name2semantic-0.tsv` | 351 行 |
| 训练配置 | `.../logs/fururu/train_s2.json` | v4 LoRA rank32 batch2 epoch8 |

**训练未产出权重**（save_every_epoch=2，停在 epoch 1/8）。

## 恢复训练（明天直接跑这条）

```powershell
cd C:\Users\86178\Documents\deepseek-harness\default-workspace\DaFeiYu\qq
gsvi\.venv\Scripts\python.exe -u scripts\ft_train.py
```

预计 30–40 分钟（6GB 显存占用 5.8GB，1.3 秒/步，8 epoch × 171 步）。

## 为跑通做的三处改动（不要再改回去）

1. `GPT_SoVITS/s2_train_v3_lora.py`：`worker_count = 0`
   沙箱禁止子进程管道，多进程 DataLoader 会 `WinError 5`。
2. `logs/fururu/2-name2text.txt`：由 `2-name2text-0.txt` 手动合并
   训练脚本读的是不带分片号的文件名。
3. `tools/my_utils.py`：gradio 导入改为 try/except 兜底
   该环境 gradio 与 gradio_client 版本不匹配，命令行用不到 WebUI。

## 训练完成后

```powershell
# 1) 切模型（不重启服务）
curl "http://127.0.0.1:9880/set_sovits_weights?weights_path=SoVITS_weights_v4/fururu_e8.ckpt"

# 2) 对比
gsvi\.venv\Scripts\python.exe -u scripts\test_voice_abc.py
```

## 其他待办（明天）

- 参考库：98 条，其中 74 条带官方文本；旧 13 条仍占约 50% 命中，考虑降权
- 千问标出的 8 条糊化台词，按 ASR 原样保留，可选择性剔除
- 语音插件已加 `say_voice` 工具 + 口语化/分段/后处理（A+B+C），需重启 AstrBot 生效
- B站侧：只读 + 写冻结（到 10-30），笔记功能已上线

## 停机状态

9880（GSVI）/ 6185（AstrBot）/ 6199（NapCat）/ 9222（Edge）均已停止。
明天用各目录下的 .bat 启动：

- `启动弗洛洛语音.bat`
- `重启AstrBot.bat`
- `启动NapCat.bat`（或你平时用的）
- `启动B站浏览器.bat`
