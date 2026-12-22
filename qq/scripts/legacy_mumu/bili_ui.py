"""B站 App 的 UI 自动化（MuMu + ADB），给"刷B站"用。

    python scripts/bili_ui.py probe             # 打印当前页面所有可见节点
    python scripts/bili_ui.py shot out.png      # 截图
    python scripts/bili_ui.py home              # 回B站首页
    python scripts/bili_ui.py open BVxxx        # 深链打开视频
    python scripts/bili_ui.py info              # 当前视频页信息（标题/UP/播放/评论数）
    python scripts/bili_ui.py comments          # 打开评论区
    python scripts/bili_ui.py comment "文字"     # 在当前视频下发一条评论
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone import (  # noqa: E402
    CONNECT, SERIAL, _run, adb, current_serial, dump_nodes, shell,
    swipe_design, tap, tap_design, type_text,
)

PKG = "tv.danmaku.bili"
HOME_TAB = (105, 1825)


def _dy(y: int) -> int:
    """设计稿 y 坐标（1080x1920）换算到当前分辨率。"""
    from phone import design_scale

    return int(y * design_scale())


def find(nodes, *, text=None, desc=None, cls=None, contains=False, min_y=None, max_y=None):
    for n in nodes:
        if min_y is not None and n["bounds"][1] < min_y:
            continue
        if max_y is not None and n["bounds"][1] > max_y:
            continue
        if cls and cls not in n["cls"]:
            continue
        for field, want in (("text", text), ("desc", desc)):
            if want is None:
                continue
            got = n[field]
            if (want in got) if contains else (got == want):
                return n
    return None


def wait(seconds: float) -> None:
    time.sleep(seconds)


def open_app() -> None:
    shell(f"monkey -p {PKG} -c android.intent.category.LAUNCHER 1")


def go_home() -> None:
    """回到B站首页。

    B 站会恢复上次页面（经常卡在某个视频/评论区），只按返回键退不出去，
    所以：先看底部标签在不在；不在就 force-stop 后冷启动，一定回到首页。
    """
    nodes = dump_nodes()
    if not _tap_home_tab(nodes):
        shell(f"am force-stop {PKG}")
        wait(1.5)
        open_app()
        wait(6)
        nodes = dump_nodes()
        if not _tap_home_tab(nodes):
            # 再等一会儿，偶尔首屏慢
            wait(3)
            _tap_home_tab(dump_nodes())
    wait(1.5)


def _tap_home_tab(nodes: list[dict]) -> bool:
    for n in nodes:
        d = n["desc"]
        if "首页" in d and "标签" in d:
            tap(*n["center"])
            wait(2.5)
            return True
        if n["text"] == "首页" and n["bounds"][3] > 1700:
            tap(*n["center"])
            wait(2.5)
            return True
    return False


def open_messages() -> bool:
    """从首页打开消息中心（右侧那个「消息」按钮）。"""
    go_home()
    nodes = dump_nodes()
    entry = None
    for n in nodes:
        d = n["desc"]
        if d.startswith("消息") or d == "消息,按钮":
            entry = n
            break
    if not entry:
        # 兜底：右上角固定位置
        tap_design(1011, 138)
        wait(2.5)
        return True
    tap(*entry["center"])
    wait(2.5)
    return True


def probe(min_y: int = 0) -> None:
    nodes = dump_nodes()
    print(f"{len(nodes)} nodes (min_y={min_y})")
    for n in nodes:
        if not (n["text"] or n["desc"]):
            continue
        x1, y1, x2, y2 = n["bounds"]
        if y1 < min_y:
            continue
        print(f'{n["cls"].split(".")[-1]:14s} ({x1},{y1},{x2},{y2}) '
              f'{"C" if n["clickable"] else " "} text={n["text"][:26]!r} desc={n["desc"][:26]!r}')


def shot(path: str) -> int:
    code, out = adb("exec-out", "screencap", "-p", timeout=120)
    Path(path).write_bytes(out)
    print(f"{path} {len(out)} bytes")
    return 0 if out else 1


def first_video_card():
    """首页推荐流里一张完整可见的视频卡（content-desc 形如 '视频,标题'）。"""
    best = None
    for n in dump_nodes():
        if not n["clickable"] or not n["desc"].startswith("视频,"):
            continue
        x1, y1, x2, y2 = n["bounds"]
        if y1 < 300 or y2 > 1700 or (x2 - x1) < 600:
            continue
        area = (x2 - x1) * (y2 - y1)
        if best is None or area > best[0]:
            best = (area, n)
    return best[1] if best else None


def open_first_video() -> dict | None:
    card = first_video_card()
    if not card:
        return None
    tap(*card["center"])
    wait(6)
    info = video_info()
    info["desc"] = card["desc"]
    return info


MUMU_DIR = r"C:\Games\MuMuPlayer\nx_main"
MUMU_MANAGER = MUMU_DIR + r"\MuMuManager.exe"
MUMU_LAUNCHER = MUMU_DIR + r"\MuMuNxLauncher.exe"


def _adb_devices() -> str:
    return _run(["devices"]).stdout.decode("utf-8", "replace")


def _mumu_info() -> dict:
    try:
        out = subprocess.run([MUMU_MANAGER, "info", "-v", "0"], cwd=MUMU_DIR,
                             capture_output=True, timeout=30).stdout.decode("utf-8", "replace")
        return json.loads(out[out.find("{"):])
    except Exception:  # noqa: BLE001
        return {}


def _mumu_launch() -> tuple[bool, str]:
    """调 MuMuManager 启动实例；返回 (成功, errmsg)。"""
    try:
        proc = subprocess.run([MUMU_MANAGER, "control", "-v", "0", "launch"], cwd=MUMU_DIR,
                              capture_output=True, timeout=90)
        out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        if "mainnx connect failed" in out:
            return False, "mainnx connect failed"
        return proc.returncode == 0, out.strip()[:120]
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:120]


_launch_failed_until = 0.0


def ensure_emulator(wait_seconds: int = 90, verbose: bool = True) -> bool:
    """确保 MuMu 在跑、adb 连得上；没启动就自己把它拉起来。

    失败要**快**：MuMu 的主进程起不来时不再干等几分钟，而是重试一轮就放弃，
    并且 10 分钟内不再尝试（免得每次刷B站都先卡一分钟）。
    """
    global _launch_failed_until
    deadline = time.time() + wait_seconds
    if current_serial():
        return True
    if time.time() < _launch_failed_until:
        if verbose:
            print("[phone] 上次启动失败，10 分钟内不再尝试")
        return False

    if verbose:
        print("[phone] 模拟器没连上，尝试启动 MuMu ...")
    launched = False
    for attempt in range(1):  # 主进程起不来时重试也没用，只试一次
        try:
            if not _process_running("MuMuNxLauncher.exe"):
                subprocess.Popen([MUMU_LAUNCHER], cwd=MUMU_DIR,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(6)
        except Exception as exc:  # noqa: BLE001
            if verbose:
                print(f"[phone] 启动 launcher 失败: {exc}")
        ok, msg = _mumu_launch()
        if verbose:
            print(f"[phone] launch: ok={ok} msg={msg}")
        if ok:
            launched = True
            break

    if not launched:
        _launch_failed_until = time.time() + 600
        if verbose:
            print("[phone] MuMu 主进程起不来（mainnx connect failed），放弃本轮")
        return False

    # 等安卓起来（最多 wait_seconds）
    booted = False
    while time.time() < deadline:
        info = _mumu_info()
        if info.get("is_android_started"):
            booted = True
            break
        time.sleep(4)
    if verbose:
        print(f"[phone] Android 已启动: {booted}")
    if not booted:
        return False

    # 等 adb 连上
    while time.time() < deadline:
        if current_serial(refresh=True):
            if verbose:
                print(f"[phone] adb 已连接: {current_serial()}")
            # 关掉系统动画，界面切换能快一半（她说"滑一下要等一下"就是这些动画+渲染在拖）
            for k, v in (("window_animation_scale", "0"),
                         ("transition_animation_scale", "0"),
                         ("animator_duration_scale", "0")):
                _run(["-s", current_serial() or CONNECT, "shell", "settings", "put", "global", k, v])
            # 注意：不再 hide_window —— 窗口被藏起来后模拟器会停止渲染，
            # 截图容易拿到绿屏/黑屏，也会让后续 uiautomator 拿不到界面。
            return True
        _run(["connect", CONNECT])
        _run(["reconnect", "offline"])
        time.sleep(5)

    if verbose:
        print("[phone] 模拟器最终没连上")
    return False


def _process_running(name: str) -> bool:
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}"],
                             capture_output=True, timeout=20).stdout.decode("gbk", "replace")
        return name.lower() in out.lower()
    except Exception:  # noqa: BLE001
        return False


def open_video(bvid: str) -> None:
    """深链打开视频并等页面加载。"""
    shell(f"am start -a android.intent.action.VIEW -d 'bilibili://video/{bvid}'")
    wait(6)


def like_video() -> bool:
    """给当前视频点赞（视频页那个大赞）。"""
    for n in dump_nodes():
        d = n["desc"]
        if d.startswith("点赞") and ("个点赞" in d or "个赞" in d):
            tap(*n["center"])
            wait(1.2)
            print("已点赞视频")
            return True
    print("没找到视频点赞按钮")
    return False


def collect_video() -> bool:
    """收藏当前视频。"""
    for n in dump_nodes():
        if n["desc"].startswith("收藏"):
            tap(*n["center"])
            wait(2.0)
            # 收藏后可能弹收藏夹面板，按返回收掉
            shell("input keyevent KEYCODE_BACK")
            wait(0.8)
            print("已收藏视频")
            return True
    print("没找到收藏按钮")
    return False


def like_comment(index: int = 0) -> bool:
    """给评论区里的某条评论点赞（0 = 最上面那条）。"""
    nodes = dump_nodes()
    cands = [
        n for n in nodes
        if n["desc"].startswith("点赞") and "个点赞" not in n["desc"] and n["bounds"][1] > _dy(900)
    ]
    if not cands:
        print("评论区没有可点赞的按钮")
        return False
    target = cands[min(index, len(cands) - 1)]
    tap(*target["center"])
    wait(1.0)
    print(f"已点赞评论（第 {index + 1} 条）")
    return True


def comment_texts(limit: int = 5) -> list[str]:
    """把当前评论区的正文抓出来（给"从评论里学习"用）。"""
    out: list[str] = []
    for n in dump_nodes():
        t = (n["text"] or "").strip()
        if len(t) >= 8 and n["bounds"][1] > _dy(700) and not t.startswith("@"):
            if t not in out:
                out.append(t)
        if len(out) >= limit:
            break
    return out


def video_info() -> dict:
    nodes = dump_nodes()
    info = {"title": "", "up": "", "play": "", "comments": ""}
    for n in nodes:
        t = n["text"]
        if t.endswith("播放") and not info["play"]:
            info["play"] = t
        if t in ("评论",) and not info["comments"]:
            idx = nodes.index(n)
            if idx + 1 < len(nodes):
                nxt = nodes[idx + 1]["text"]
                if nxt.isdigit():
                    info["comments"] = nxt
        if n["desc"].startswith("up主") and not info["up"]:
            m = re.search(r"up主(.+?)，", n["desc"])
            if m:
                info["up"] = m.group(1)
    # 标题：视频页第一条较长的 TextView
    for n in nodes:
        if n["cls"].endswith("TextView") and 10 <= len(n["text"]) <= 60 and not n["text"].endswith("播放"):
            info["title"] = n["text"]
            break
    return info


def open_comments() -> bool:
    nodes = dump_nodes()
    node = find(nodes, text="评论")
    if not node:
        return False
    tap(*node["center"])
    wait(3)
    return True


def _find_comment_box(nodes: list[dict]) -> dict | None:
    """找评论输入条：底部提示文字 / EditText / 底部那一条。"""
    for hint in ("喵两句", "说点什么", "发条评论", "说两句", "友善", "评论区", "妙评", "等你"):
        node = find(nodes, text=hint, contains=True)
        if node:
            return node
    node = find(nodes, cls="EditText")
    if node:
        return node
    for n in nodes:
        x1, y1, x2, y2 = n["bounds"]
        if y1 > _dy(1740) and y2 <= _dy(1925) and n["text"].strip() and (y2 - y1) < 140:
            return n
    return None


def _insert_mention(mention: str) -> None:
    """光标移到开头后插入 @（调用前应已点开输入框）。"""
    shell("input keyevent KEYCODE_MOVE_HOME")
    wait(0.8)
    tap_design(400, 1790)          # 输入框上方的「@」图标
    wait(1.8)
    type_text(mention)
    wait(2.5)
    cand = (find(dump_nodes(), desc="提及用户候选", contains=True)
            or find(dump_nodes(), text=mention))
    if cand:
        tap(*cand["center"])
        wait(1.8)
        print(f"已插入 @{mention}")
    else:
        print("没找到 @ 候选，正文仍然会发出去")


def _box_text() -> str:
    node = find(dump_nodes(), cls="EditText")
    return (node["text"] or "") if node else ""


def comment(text: str, mention: str = "") -> bool:
    """在当前视频页发一条评论；mention 填昵称就插入可点击的 @。

    顺序很重要：**先打正文，再把光标移到开头插入 @**。
    反过来做的话，选完 @ 候选之后输入法连接会断，正文一个字都打不进去
    （表现就是评论里只有一个 @）——这是之前踩过的坑。
    """
    if not open_comments():
        print("没找到评论入口")
        return False
    box = None
    for _ in range(3):
        box = _find_comment_box(dump_nodes())
        if box:
            break
        swipe_design(540, 1500, 540, 900)
        wait(1.5)
    if not box:
        print("没找到输入框，按底部固定位置盲点")
        tap_design(300, 1854)
    else:
        tap(*box["center"])
    wait(1.8)

    probe = re.sub(r"\s", "", text)[:6]

    def body_landed(cur: str) -> bool:
        return bool(probe) and probe in re.sub(r"\s", "", cur or "")

    # 1) 正文（只打一次；确认没进去才补，且补之前先清空，避免出现两遍）
    type_text(text)
    wait(1.2)
    cur = _box_text()
    if not body_landed(cur):
        wait(1.2)
        cur = _box_text()
    if not body_landed(cur):
        print(f"正文没进去（当前={cur[:24]!r}），清空后重打一次")
        edit = find(dump_nodes(), cls="EditText")
        if edit:
            tap(*edit["center"])
            wait(0.6)
        shell("input keyevent KEYCODE_MOVE_END")
        _clear_field()
        wait(0.4)
        type_text(text)
        wait(1.2)

    # 2) 光标回到开头，再插 @
    if mention:
        _insert_mention(mention)

    # 3) 发布前查重：正文出现两次就清掉重来（只重来一次）
    cur = _box_text()
    compact = re.sub(r"\s", "", cur)
    if probe and compact.count(probe) >= 2:
        print("正文重复了，清空重打")
        edit = find(dump_nodes(), cls="EditText")
        if edit:
            tap(*edit["center"])
            wait(0.6)
        shell("input keyevent KEYCODE_MOVE_END")
        _clear_field()
        wait(0.4)
        type_text(text)
        wait(1.2)
        if mention:
            _insert_mention(mention)

    nodes = dump_nodes()
    send = (find(nodes, text="发布") or find(nodes, text="发送")
            or find(nodes, desc="发送") or find(nodes, desc="发布"))
    if not send:
        print("没找到发送按钮")
        return False
    tap(*send["center"])
    wait(2.5)
    shell("input keyevent KEYCODE_BACK")  # 收起评论面板，留个干净界面
    wait(1.0)
    print("已点发送")
    return True


def _clear_field() -> None:
    shell("input keyevent " + " ".join(["67"] * 80))


def reply_in_thread(text: str, dry_run: bool = False) -> bool:
    """在当前页面回复某条评论：点「回复」→ 清掉自带的「回复 某某: 」前缀 → 输入 → 发布。

    清前缀是为了不出现 @ 效果（用户要求回复时不 @）。
    """
    nodes = dump_nodes()
    buttons = [n for n in nodes
               if (n["text"] == "回复" or n["desc"] == "回复") and n["bounds"][1] > _dy(600)]
    if not buttons:
        print("没找到「回复」按钮")
        return False
    # 取离屏幕中线最近的那个（点开通知后，目标评论一般在中间）
    target = min(buttons, key=lambda n: abs(n["center"][1] - 960))
    if dry_run:
        print(f"[dry-run] 会点「回复」 {target['bounds']}，然后输入：{text[:30]}")
        return True
    tap(*target["center"])
    wait(2.2)

    nodes = dump_nodes()
    box = find(nodes, cls="EditText")
    if not box:
        print("没有回复输入框")
        return False
    tap(*box["center"])
    wait(1.0)
    shell("input keyevent KEYCODE_MOVE_END")
    _clear_field()          # 清掉 App 自带的「回复 某某: 」
    wait(0.5)
    type_text(text)
    wait(1.2)
    nodes = dump_nodes()
    send = find(nodes, text="发布") or find(nodes, text="发送")
    if not send:
        print("没找到发布按钮")
        return False
    tap(*send["center"])
    wait(2.5)
    shell("input keyevent KEYCODE_BACK")
    wait(1.0)
    print("已回复（不带 @）")
    return True


def post_dynamic(text: str) -> bool:
    """发一条图文动态（纯文字）。"""
    go_home()
    tap_design(540, 1848)          # 底部「发布」
    wait(2.5)
    tab = find(dump_nodes(), text="发图文")
    if not tab:
        print("没找到「发图文」")
        return False
    tap(*tab["center"])
    wait(3.5)
    nodes = dump_nodes()
    body = None
    for n in nodes:
        if n["cls"].endswith("EditText") and n["bounds"][3] - n["bounds"][1] > 200:
            body = n
            break
    if body is None:
        for n in nodes:
            if n["cls"].endswith("EditText"):
                body = n
    if body is None:
        print("没找到动态输入框")
        return False
    tap(*body["center"])
    wait(1.5)
    _clear_field()
    wait(0.8)
    type_text(text)
    wait(1.5)
    send = None
    for n in dump_nodes():
        if n["text"] == "发布" and n["bounds"][1] < 300:
            send = n
            break
    if not send:
        print("没找到发布按钮")
        return False
    tap(*send["center"])
    wait(3.0)
    print("已点发布")
    return True


def reply_text(text: str) -> bool:
    """在已经打开「回复」输入框的情况下，填入内容并发布。

    回复框的 EditText 会预填「回复 某人: 」，所以直接追加内容即可。
    """
    nodes = dump_nodes()
    box = find(nodes, cls="EditText")
    if not box:
        print("没有回复输入框")
        return False
    tap(*box["center"])
    wait(1.2)
    type_text(text)
    wait(1.2)
    send = (find(dump_nodes(), text="发布") or find(dump_nodes(), text="发送"))
    if not send:
        print("没找到发布按钮")
        return False
    tap(*send["center"])
    wait(2.5)
    shell("input keyevent KEYCODE_BACK")
    wait(1.0)
    print("已回复")
    return True


def open_reply_list() -> bool:
    """消息中心 →「回复与@」。返回是否点进去了。"""
    open_messages()
    node = None
    for _ in range(3):
        nodes = dump_nodes()
        for n in nodes:
            if "回复与@" in (n["desc"] + n["text"]):
                node = n
                break
        if node:
            break
        wait(1.5)
    if not node:
        print("没找到「回复与@」入口")
        return False
    tap(*node["center"])
    wait(3)
    return True


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    if cmd == "probe":
        probe()
    elif cmd == "shot":
        return shot(rest[0])
    elif cmd == "home":
        go_home()
        print("ok")
    elif cmd == "open":
        shell("am", "start", "-a", "android.intent.action.VIEW", "-d", f"bilibili://video/{rest[0]}")
        wait(6)
        print(video_info())
    elif cmd == "info":
        print(video_info())
    elif cmd == "comments":
        print("ok" if open_comments() else "fail")
    elif cmd == "comment":
        print("ok" if comment(rest[0]) else "fail")
    elif cmd == "dynamic":
        print("ok" if post_dynamic(rest[0]) else "fail")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
