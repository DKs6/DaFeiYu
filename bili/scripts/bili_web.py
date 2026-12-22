"""Drive 哔哩哔哩网页版 through Edge's DevTools protocol (CDP).

为什么用网页版而不是 PC 客户端：客户端是受限的 Electron 打包，命令行开关会被拒绝
（实测 `bad option: --remote-debugging-port`），没法开调试端口；而 Edge 可以，
打开的就是「电脑上的 B站」，点赞/收藏/评论都能按 DOM 精确点，不靠坐标。

用法：
    python scripts/bili_web.py launch      # 起一个带调试端口的 Edge（登录态存在 qq\\bili_profile）
    python scripts/bili_web.py targets     # 看看现在有哪些页面
    python scripts/bili_web.py video BV1xx # 在当前页打开视频
    python scripts/bili_web.py like        # 点赞当前视频
    python scripts/bili_web.py collect     # 收藏
    python scripts/bili_web.py comment "文字"
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
PROFILE = ROOT / "bili_profile"
PORT = 9222
EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def _http(path: str, timeout: float = 6.0):
    url = f"http://127.0.0.1:{PORT}{path}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def cdp_alive() -> bool:
    try:
        _http("/json/version")
        return True
    except Exception:  # noqa: BLE001
        return False


def launch(wait: float = 12.0) -> bool:
    """起 Edge（带调试端口）。已经开着就直接返回。"""
    if cdp_alive():
        return True
    edge = next((p for p in EDGE_CANDIDATES if Path(p).exists()), None)
    if not edge:
        raise RuntimeError("找不到 Edge")
    PROFILE.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(
        [edge, f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFILE}",
         "--no-first-run", "--no-default-browser-check",
         "https://www.bilibili.com"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    deadline = time.time() + wait
    while time.time() < deadline:
        if cdp_alive():
            return True
        time.sleep(0.5)
    return cdp_alive()


def targets() -> list[dict]:
    return [t for t in _http("/json") if t.get("type") == "page"]


TAB_MARK = "dafeiyu"
TAB_STATE = ROOT / "bili_tab.json"


def _load_tab_id() -> str:
    try:
        return json.loads(TAB_STATE.read_text(encoding="utf-8")).get("id") or ""
    except Exception:  # noqa: BLE001
        return ""


def _save_tab_id(tid: str) -> None:
    try:
        TAB_STATE.write_text(json.dumps({"id": tid, "ts": time.time()}), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _find_tab() -> dict | None:
    pages = targets()
    tid = _load_tab_id()
    if tid:
        for t in pages:
            if t.get("id") == tid:
                return t
    for t in pages:
        if TAB_MARK in (t.get("url") or ""):
            _save_tab_id(t.get("id") or "")
            return t
    return None


def _browser_ws() -> str | None:
    try:
        return _http("/json/version").get("webSocketDebuggerUrl")
    except Exception:  # noqa: BLE001
        return None


async def _create_tab_async() -> dict | None:
    import websockets

    ws_url = _browser_ws()
    if not ws_url:
        return None
    async with websockets.connect(ws_url, max_size=8 * 1024 * 1024) as ws:
        await ws.send(json.dumps({
            "id": 1, "method": "Target.createTarget",
            "params": {"url": f"https://www.bilibili.com/#{TAB_MARK}"},
        }))
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
            if msg.get("id") == 1:
                return msg.get("result") or {}
    return None


def _create_tab_sync() -> bool:
    """用 HTTP 的 /json/new 开标签页（同步，避免在事件循环里 asyncio.run 报错）。"""
    import urllib.parse

    url = f"http://127.0.0.1:{PORT}/json/new?url=" + urllib.parse.quote(
        f"https://www.bilibili.com/#{TAB_MARK}", safe="")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for method in ("PUT", "GET"):
        try:
            req = urllib.request.Request(url, method=method)
            with opener.open(req, timeout=10) as resp:
                body = resp.read().decode("utf-8", "replace")
            try:
                tid = json.loads(body).get("id") or ""
                if tid:
                    _save_tab_id(tid)
            except Exception:  # noqa: BLE001
                pass
            return True
        except Exception:  # noqa: BLE001
            continue
    return False


def ensure_tab() -> dict | None:
    """她自己专属的标签页：永远复用同一个（记 targetId），不抢用户正在看的那个。"""
    tab = _find_tab()
    if tab:
        return tab
    if _create_tab_sync():
        for _ in range(15):
            time.sleep(0.5)
            tab = _find_tab()
            if tab:
                return tab
    return _find_tab()


def _page_ws() -> str | None:
    tab = ensure_tab()
    if tab:
        return tab["webSocketDebuggerUrl"]
    pages = targets()
    return pages[0]["webSocketDebuggerUrl"] if pages else None


async def _eval_async(expr: str, await_promise: bool = True) -> str:
    import websockets

    ws_url = _page_ws()
    if not ws_url:
        raise RuntimeError("没有可用的页面")
    async with websockets.connect(ws_url, max_size=8 * 1024 * 1024) as ws:
        await ws.send(json.dumps({
            "id": 1, "method": "Runtime.evaluate",
            "params": {"expression": expr, "returnByValue": True,
                       "awaitPromise": await_promise},
        }))
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
            if msg.get("id") == 1:
                result = msg.get("result", {})
                if "exceptionDetails" in result:
                    return json.dumps(result["exceptionDetails"], ensure_ascii=False)
                return json.dumps(result.get("result", {}).get("value"), ensure_ascii=False)


def js(expr: str) -> str:
    return asyncio.run(_eval_async(expr))


async def _cdp_async(method: str, params: dict | None = None) -> dict:
    import websockets

    ws_url = _page_ws()
    if not ws_url:
        raise RuntimeError("没有可用的页面")
    async with websockets.connect(ws_url, max_size=8 * 1024 * 1024) as ws:
        await ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
            if msg.get("id") == 1:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})


def cdp(method: str, params: dict | None = None) -> dict:
    return asyncio.run(_cdp_async(method, params))


def get_cookies() -> dict[str, str]:
    """从浏览器里读 B站 cookie（比去翻 Chromium 的加密 cookie 库可靠）。"""
    result = cdp("Network.getCookies", {"urls": ["https://www.bilibili.com", "https://api.bilibili.com"]})
    out = {}
    for c in result.get("cookies", []):
        if "bilibili" in (c.get("domain") or ""):
            out[c["name"]] = c["value"]
    return out


# ---------- 首页推荐流：真的往下刷 ----------
FEED_JS = r"""
(() => {
  const out = [];
  const seen = new Set();
  for (const card of document.querySelectorAll('.bili-video-card, .feed-card')) {
    const a = card.querySelector('a[href*="/video/BV"]');
    if (!a) continue;
    const m = (a.getAttribute('href') || '').match(/video\/(BV[0-9A-Za-z]+)/);
    if (!m || seen.has(m[1])) continue;
    seen.add(m[1]);
    const tEl = card.querySelector('.bili-video-card__info--tit, .title, h3');
    const r = card.getBoundingClientRect();
    out.push({
      bvid: m[1],
      title: ((tEl && tEl.innerText) || a.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 80),
      y: Math.round(r.top + window.scrollY),
      visible: r.bottom > 0 && r.top < window.innerHeight
    });
  }
  return JSON.stringify({items: out, y: Math.round(window.scrollY),
                         h: document.documentElement.scrollHeight,
                         vh: window.innerHeight});
})()
"""


def page_state() -> dict:
    try:
        return json.loads(json.loads(js(FEED_JS)))
    except Exception:  # noqa: BLE001
        return {"items": [], "y": 0, "h": 0, "vh": 0}


def is_video_page() -> bool:
    try:
        return "/video/BV" in (js("location.href") or "")
    except Exception:  # noqa: BLE001
        return False


def page_path() -> str:
    try:
        return (js("location.pathname") or "").strip('"')
    except Exception:  # noqa: BLE001
        return ""


def is_home() -> bool:
    p = page_path()
    return p in ("/", "", "/index.html")


def open_home(wait: float = 8.0) -> bool:
    """回到首页（不是“只要还在 bilibili.com 就不动”——视频页也在这个域名下）。"""
    if is_home():
        return True
    js("location.href='https://www.bilibili.com/#dafeiyu'; 'ok'")
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.8)
        if is_home():
            time.sleep(1.2)
            return True
    return is_home()


def wait_feed(timeout: float = 15.0) -> dict:
    """等首页的卡片渲染出来（刚导航过来时是空的）。"""
    deadline = time.time() + timeout
    st = page_state()
    while time.time() < deadline:
        if st.get("items"):
            return st
        time.sleep(1.2)
        st = page_state()
    return st


def scroll_to(y: int) -> None:
    js(f"window.scrollTo(0, {max(0, int(y))}); 'ok'")
    time.sleep(1.2)


def scroll_by(px: int = 900) -> None:
    js(f"window.scrollBy(0, {int(px)}); 'ok'")


def scroll_feed(rounds: int = 2, px: int = 900, pause: float = 1.6) -> dict:
    """往下滑几屏，等懒加载出来，再读当前屏的卡片。"""
    for _ in range(max(1, rounds)):
        scroll_by(px)
        time.sleep(pause)
    return page_state()


def scroll_until_new(known: set[str], max_rounds: int = 8, px: int = 900) -> dict:
    """一直往下滑，直到出现已知集合之外的新卡片（或到底了）。"""
    st = page_state()
    for _ in range(max_rounds):
        fresh = [i for i in st["items"] if i["bvid"] not in known]
        if fresh:
            return st
        scroll_by(px)
        time.sleep(1.8)
        st = page_state()
        if st["y"] + st["vh"] >= st["h"] - 50:  # 到底了
            break
    return st


def navigate(url: str) -> str:
    return js(f"location.href = {json.dumps(url)}; 'navigating'")


def insert_text(text: str) -> None:
    """用 CDP 往当前焦点里打字（比直接改 value 更像真人，React/Quill 也认）。"""
    cdp("Input.insertText", {"text": text})
    time.sleep(0.4)


FIND_COMPOSER = r"""
(() => {
  const vis = el => el && el.offsetParent !== null;
  const cands = [...document.querySelectorAll('[contenteditable="true"], textarea')].filter(vis);
  if (!cands.length) return JSON.stringify({found: false, reason: '没有输入框（可能未登录）'});
  const el = cands[0];
  const r = el.getBoundingClientRect();
  return JSON.stringify({found: true, cls: (el.className || '').toString().slice(0, 40),
                         x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
                         text: (el.innerText || el.value || '').slice(0, 40)});
})()
"""

FIND_PUBLISH = r"""
(() => {
  const btns = [...document.querySelectorAll('div, button, span')].filter(el => {
    const t = (el.innerText || '').trim();
    return el.offsetParent && t === '发布';
  });
  if (!btns.length) return JSON.stringify({found: false});
  const el = btns[btns.length - 1];
  const r = el.getBoundingClientRect();
  return JSON.stringify({found: true, cls: (el.className || '').toString().slice(0, 40),
                         x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)});
})()
"""


def _click_xy(x: int, y: int) -> None:
    for t in ("mousePressed", "mouseReleased"):
        cdp("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})
        time.sleep(0.05)


def comment_via_ui(text: str, wait: float = 3.0) -> tuple[bool, str]:
    """在视频页里像人一样把评论打进去并点发布。返回 (成功, 原因)。"""
    try:
        if not is_video_page():
            return False, "不在视频页"
        # 评论区一般要往下滚才加载
        js("window.scrollTo(0, document.body.scrollHeight * 0.55); 'ok'")
        time.sleep(wait)
        info = json.loads(json.loads(js(FIND_COMPOSER)))
        if not info.get("found"):
            return False, info.get("reason") or "找不到评论框"
        _click_xy(info["x"], info["y"])
        time.sleep(0.6)
        insert_text(text)
        time.sleep(0.6)
        after = json.loads(json.loads(js(FIND_COMPOSER)))
        if text[:8] not in (after.get("text") or ""):
            return False, f"文字没进去（当前：{(after.get('text') or '')[:20]}）"
        pub = json.loads(json.loads(js(FIND_PUBLISH)))
        if not pub.get("found"):
            return False, "找不到发布按钮"
        _click_xy(pub["x"], pub["y"])
        time.sleep(3.0)
        left = json.loads(json.loads(js(FIND_COMPOSER)))
        if text[:8] in (left.get("text") or ""):
            return False, "点了发布但输入框还在（可能被拦）"
        return True, "已发布"
    except Exception as exc:  # noqa: BLE001
        return False, f"UI 发评论异常: {exc}"


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    if cmd == "launch":
        print("launched:", launch())
    elif cmd == "targets":
        for t in targets():
            print(t.get("type"), t.get("url", "")[:80])
    elif cmd == "eval":
        print(js(argv[1]))
    elif cmd == "video":
        print(js(f"location.href='https://www.bilibili.com/video/{argv[1]}'; 'ok'"))
    elif cmd == "like":
        print(js("""
        (() => {
          const el = document.querySelector('.video-like, .like, [class*=like]');
          if (!el) return 'no like button';
          el.click();
          return 'clicked like';
        })()
        """))
    elif cmd == "collect":
        print(js("""
        (() => {
          const el = document.querySelector('.video-fav, .collect, [class*=fav]');
          if (!el) return 'no fav button';
          el.click();
          return 'clicked fav';
        })()
        """))
    elif cmd == "comment":
        text = argv[1] if len(argv) > 1 else ""
        print(js(f"""
        (() => {{
          const box = document.querySelector('textarea, .comment-send .input, [contenteditable=true]');
          if (!box) return 'no comment box';
          box.focus();
          box.value = {json.dumps(text)};
          box.dispatchEvent(new Event('input', {{bubbles: true}}));
          return 'filled';
        }})()
        """))
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
