"""Generate an HTML proofreading tool: inline audio + editable text + CSV export."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
JSONL = ROOT / "cache" / "game_voice_sv.jsonl"
OUT = ROOT / "docs" / "game-voice-proofread.html"
AUDIO_REL = "../cache/game_voice_pcm"


def main() -> int:
    rows = []
    for line in JSONL.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    rows.sort(key=lambda r: r["file"])
    data = [{"f": r["file"], "s": r["secs"], "e": r.get("emotion", ""),
             "t": r.get("asr", "")} for r in rows]
    payload = json.dumps(data, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<title>游戏语音校对 · 弗洛洛</title>
<style>
 body{{font-family:system-ui,"Microsoft YaHei",sans-serif;margin:16px;background:#111;color:#eee}}
 h1{{font-size:18px;margin:0 0 8px}}
 .bar{{position:sticky;top:0;background:#111;padding:8px 0;z-index:9;border-bottom:1px solid #333}}
 button{{background:#2b6cb0;color:#fff;border:0;border-radius:4px;padding:6px 12px;margin-right:8px;cursor:pointer}}
 button.gray{{background:#444}}
 #stat{{margin-left:8px;color:#9ae6b4}}
 table{{border-collapse:collapse;width:100%;margin-top:8px}}
 td{{border-bottom:1px solid #2a2a2a;padding:6px;vertical-align:top}}
 td.n{{color:#888;width:40px;text-align:right}}
 audio{{width:220px}}
 textarea{{width:100%;background:#1b1b1b;color:#eee;border:1px solid #333;border-radius:4px;
   padding:6px;font-size:14px;min-height:44px;resize:vertical}}
 .bad{{background:#3b1d1d}} .ok{{background:#16301f}}
 .meta{{color:#888;font-size:12px}}
</style></head><body>
<h1>游戏语音校对 · 351 条</h1>
<div class="bar">
  <button onclick="exportCSV()">导出 CSV</button>
  <button class="gray" onclick="markAll('ok')">全部标 ok</button>
  <button class="gray" onclick="filterRows('unmarked')">只看未标记</button>
  <button class="gray" onclick="filterRows('all')">显示全部</button>
  <span id="stat"></span>
</div>
<table id="t"></table>
<script>
const DATA = {payload};
const AUD = "{AUDIO_REL}/";
const t = document.getElementById('t');
DATA.forEach((d,i)=>{{
  const tr=document.createElement('tr'); tr.dataset.i=i; tr.dataset.state='unset';
  tr.innerHTML = `
    <td class="n">${{i+1}}</td>
    <td><audio controls preload="none" src="${{AUD}}${{d.f}}"></audio>
        <div class="meta">${{d.f}} · ${{d.s}}s · ${{d.e}}</div></td>
    <td><textarea id="ta${{i}}" oninput="onEdit(${{i}})">${{d.t.replace(/</g,'&lt;')}}</textarea></td>
    <td style="width:120px">
      <button class="gray" onclick="setState(${{i}})">标 ok / bad</button>
      <div class="meta" id="st${{i}}">未标</div>
    </td>`;
  t.appendChild(tr);
}});
function onEdit(i){{
  const tr=document.querySelector(`tr[data-i="${{i}}"]`);
  const ta=document.getElementById('ta'+i);
  const edited = ta.value.trim() !== DATA[i].t;
  tr.dataset.edited = edited ? '1' : '';
  ta.style.borderColor = edited ? '#d69e2e' : '#333';
  if(edited && tr.dataset.state==='ok'){{
    tr.dataset.state='unset'; tr.className='';
    document.getElementById('st'+i).textContent='已修改';
  }}
  stat();
}}
function setState(i){{
  const tr=document.querySelector(`tr[data-i="${{i}}"]`);
  tr.dataset.state = tr.dataset.state==='unset'?'ok':(tr.dataset.state==='ok'?'bad':'unset');
  tr.className = tr.dataset.state==='ok'?'ok':(tr.dataset.state==='bad'?'bad':'');
  document.getElementById('st'+i).textContent = tr.dataset.state==='unset'?'未标':tr.dataset.state;
  stat();
}}
function markAll(s){{document.querySelectorAll('#t tr').forEach(tr=>{{tr.dataset.state=s;tr.className=s;
  document.getElementById('st'+tr.dataset.i).textContent=s;}}); stat();}}
function filterRows(mode){{
  document.querySelectorAll('#t tr').forEach(tr=>{{
    tr.style.display = (mode==='unmarked' && tr.dataset.state!=='unset') ? 'none':'';
  }});
}}
function stat(){{
  const rows=[...document.querySelectorAll('#t tr')];
  const ok=rows.filter(r=>r.dataset.state==='ok').length;
  const bad=rows.filter(r=>r.dataset.state==='bad').length;
  const edited=rows.filter(r=>r.dataset.edited==='1').length;
  document.getElementById('stat').textContent = `已标 ok ${{ok}} / bad ${{bad}} / 已改文本 ${{edited}} / 共 ${{rows.length}}`;
}}
function exportCSV(){{
  let out='file,secs,emotion,asr,correct\\n';
  DATA.forEach((d,i)=>{{
    const tr=document.querySelector(`tr[data-i="${{i}}"]`);
    const ta=document.getElementById('ta'+i);
    const txt=ta.value.trim();
    const edited = txt !== d.t;
    const state=tr.dataset.state;
    let correct;
    if (state==='bad') correct = 'bad';
    else if (edited) correct = txt;          // 改过就用改的，哪怕标了 ok
    else if (state==='ok') correct = 'ok';
    else correct = txt;
    out += `"${{d.f}}",${{d.s}},"${{d.e}}","${{d.t.replace(/"/g,"'")}}","${{correct.replace(/"/g,"'")}}"\\n`;
  }});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([out],{{type:'text/csv;charset=utf-8'}}));
  a.download='game-voice-corrected.csv'; a.click();
}}
stat();
</script></body></html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"已生成 {OUT}（{len(data)} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
