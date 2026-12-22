"""把一批四段測試的結果檔縮成報表用的一個檔（只留報表會用到的欄位）。
用法：python3 縮小結果檔.py <批次>   例：python3 縮小結果檔.py M23
讀 測試報告/結果/<批次>_回歸.json、_出圖.json、_描述連結.json、_盲測.json（有的話還有 _修正.json），寫 <批次>_報告用.json。
"""
import json, sys
from pathlib import Path
D = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "結果"
B = sys.argv[1]
L = lambda n: json.load(open(D / f"{B}_{n}.json"))
rg, it, dl, bl = L("回歸"), L("出圖"), L("描述連結"), L("盲測")
ck = lambda rows: [[c["name"], c["ok"]] for c in rows]
lst = lambda r: r["items"] if r["got"] == "show" else r["choices"] if r["got"] == "ask" else []
nopng = lambda xs: [x[:-4] if x.endswith(".png") else x for x in xs]
out = {
    "batch": B,
    "regress": {"checks": ck(rg["checks"]), "answers": rg["answers"], "stats": rg["stats"]},
    "single": [[r["no"], r["got"], lst(r), r["state"], r["ok"], r["ttft"], r["total"], r["items_s"]] for r in it["single"]["乙"]],
    "dialogues": [[[t["got"], lst(t), t["state"], t["ok"], t["ttft"], t["total"]] for t in g["turns"]] for g in it["dialogues"]],
    "sweep": [[x["sim"], x["gap"], x["ok"]] for x in it["sweep"]],
    "suggest": [[x["no"], x["chars"], x["rank"], x.get("skip")] for x in it["suggest"]],
    "checks": ck(it["checks"]),
    "desc": {"rows": [[r["no"], r["img"], r["img_got"], r["img_ok"], r["link"], r["link_got"], r["link_ok"], r["state"], r["ttft"], r["total"], r["extra_s"]] for r in dl["rows"]],
             "checks": ck(dl["checks"])},
    "blind": {"rows": [[r["no"], r["ok"], r["result"], nopng(r["items"]), nopng(r["choices"]), len(r["links"]), r["find_q"], r["ttft"], r["total"], r["extra_s"], r["find_s"]] for r in bl["rows"]],
              "checks": ck(bl["checks"])},
}
if (D / f"{B}_修正.json").exists():      # 修正與解法測試（M36 起才有），整份都用得到
    out["fix"] = L("修正")
json.dump(out, open((Path(sys.argv[3]) if len(sys.argv) > 3 else D) / f"{B}_報告用.json", "w"), ensure_ascii=False)
print("寫好", D / f"{B}_報告用.json")
