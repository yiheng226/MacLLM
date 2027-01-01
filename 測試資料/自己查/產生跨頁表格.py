"""做一份測試用的手冊：兩張長表格，標題都只印在第一頁。A 表第二頁的欄寬一樣；B 表第二頁欄寬不一樣，程式不敢接，要靠 AI 自己翻前一頁。"""
import pymupdf
d = pymupdf.open()


def table(title, rows, xs, top=90):
    p = d.new_page()
    if title:
        p.insert_text((50, 70), title, fontsize=14)
    for r in range(len(rows) + 1):
        p.draw_line((xs[0], top + r * 20), (xs[-1], top + r * 20))
    for x in xs:
        p.draw_line((x, top), (x, top + len(rows) * 20))
    for r, row in enumerate(rows):
        for c, t in enumerate(row):
            p.insert_text((xs[c] + 4, top + r * 20 + 14), t, fontsize=10)


A = [[f"AB{k:04d}", f"Roller {k}", str(k % 4 + 1), f"{k}0"] for k in range(1, 61)]
B = [[f"CD{k:04d}", str(k), str(k % 10), f"{k * 3}"] for k in range(1, 61)]
table("Table A. Maintenance parts of the QX-10", [["Part No.", "Description", "Qty", "Interval (K)"]] + A[:30], [50, 150, 330, 420, 540])
table("", A[30:], [50, 150, 330, 420, 540])
table("Table B. Warehouse list of the QX-10", [["Part No.", "Stock", "Box", "Interval (days)"]] + B[:30], [50, 150, 330, 420, 540])
table("", B[30:], [50, 190, 300, 400, 540])
d.save("跨頁表格.pdf")
