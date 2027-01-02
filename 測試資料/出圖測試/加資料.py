"""測試用：把品項.json 的圖片、連結.json 的連結放進目前打開的資料夾。直接送給系統，不用一張一張在畫面上填。"""
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("brand", "model", "group", "category", "item_name", "item_code", "weight", "unit", "color")
SEND = """async([kind,name,b64,cap,item,url])=>{ const fid=S.cur;
  const r=kind==='link' ? await fetch('/api/docs/link',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url,caption:cap,folder_id:fid})})
   : await fetch('/api/docs/image',{method:'POST',headers:{'X-Filename':encodeURIComponent(name),'X-Caption':encodeURIComponent(cap||''),'X-Item':encodeURIComponent(JSON.stringify(item)),...(fid==null?{}:{'X-Folder-Id':String(fid)})},body:Uint8Array.from(atob(b64),c=>c.charCodeAt(0))});
  return (await r.json()).error||''; }"""


def put(pg, items=(), links=()):
    """回傳沒放進去的（應該是空的）。"""
    bad = [(i["file"], e) for i in items if (e := pg.evaluate(SEND, ["img", i["file"], base64.b64encode((HERE / "圖片" / i["file"]).read_bytes()).decode(), i.get("cap", ""), {k: i[k] for k in FIELDS if i.get(k)}, ""]))]
    bad += [(x["url"], e) for x in links if (e := pg.evaluate(SEND, ["link", "", "", x["cap"], {}, x["url"]]))]
    pg.evaluate("async()=>{ await loadManuals(); render(); pollManuals(); }"); pg.wait_for_timeout(400)
    return bad
