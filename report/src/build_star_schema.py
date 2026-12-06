"""Star schema diagram -> dw_design/Star_Schema.pdf and Star_Schema.png (drawn from the real AidDW columns)."""
import csv
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docstyle as s  # registers the Calibri fonts
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "dw_design")
meta = {}
for r in csv.DictReader(open(os.path.join(HERE, "_metadata.csv"), encoding="utf-8-sig")):
    meta.setdefault(r["table"], []).append(r)

W, H = landscape(A4)
ROW, HEAD, BOXW = 10.2, 31, 200
FACT_FILL = colors.HexColor("#FFF6E0")
FACT_HEAD = colors.HexColor("#B7791F")

COLUMNS = [  # (x, [(table, subtitle), ...]) stacked from the top
    (34, [("dw.DimDate", "Used twice: reporting date (solid), commitment date (dashed)"),
          ("dw.DimDonor", "Donor Group > Donor Type > Donor > Agency"),
          ("dw.DimChannel", "Channel Category > Channel")]),
    (W / 2 - 104, [("dw.FactAidFlow", "1 row = 1 CRS activity line in 1 reporting year")]),
    (W - 34 - BOXW, [("dw.DimRecipient", "Region > Sub-region > Recipient"),
                     ("dw.DimSector", "Sector Pillar > Sector > Purpose"),
                     ("dw.DimFlowType", "Category > Flow > Finance Type > Aid Type")]),
]
TOP, GAP = 512, 20
boxes = {}
for x, items in COLUMNS:
    top = TOP
    for t, sub in items:
        boxes[t] = (x, top, sub)
        top -= HEAD + ROW * len(meta[t]) + 5 + GAP
rowpos = {}  # (table, column) -> (left x, right x, y centre)


def draw_box(c, table, x, top, subtitle):
    cols = meta[table]
    fact = table == "dw.FactAidFlow"
    w = BOXW + (12 if fact else 0)
    h = HEAD + ROW * len(cols) + 5
    c.setFillColor(FACT_FILL if fact else colors.white)
    c.setStrokeColor(FACT_HEAD if fact else s.NAVY)
    c.setLineWidth(1)
    c.roundRect(x, top - h, w, h, 4, stroke=1, fill=1)
    c.setFillColor(FACT_HEAD if fact else s.NAVY)
    c.roundRect(x, top - HEAD, w, HEAD, 4, stroke=0, fill=1)
    c.rect(x, top - HEAD, w, 6, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Calibri-Bold", 10.5)
    c.drawString(x + 6, top - 13, table.split(".")[1])
    c.setFont("Calibri", 7.3)
    c.drawString(x + 6, top - 24, subtitle)
    c.setFont("Calibri-Bold", 7.3)
    c.drawRightString(x + w - 6, top - 13, "{:,} rows".format(int(cols[0]["rows"])))
    y = top - HEAD - ROW + 1.5
    for col in cols:
        key = col["key"]
        if key:
            c.setFillColor({"PK": colors.HexColor("#C99700"), "FK": s.ACCENT, "BK": colors.HexColor("#6B8E23")}[key])
            c.setFont("Calibri-Bold", 7)
            c.drawString(x + 5, y, key)
        c.setFillColor(colors.black)
        c.setFont("Calibri-Bold" if key in ("PK", "FK") else "Calibri", 8.4)
        c.drawString(x + 20, y, col["column"])
        c.setFillColor(colors.HexColor("#777777"))
        c.setFont("Calibri", 7.4)
        c.drawRightString(x + w - 5, y, col["type"] + ("" if col["nullable"] == "NO" else " null"))
        rowpos[(table, col["column"])] = (x, x + w, y + 2.8)
        y -= ROW


def link(c, fact_col, dim, dim_col, lane, dashed=False, dy_shift=0):
    fx1, fx2, fy = rowpos[("dw.FactAidFlow", fact_col)]
    dx1, dx2, dy = rowpos[(dim, dim_col)]
    dy += dy_shift
    left = dx2 < fx1
    x1, x2 = (fx1, dx2) if left else (fx2, dx1)
    mid = (x2 + 14 + lane * 11) if left else (x2 - 14 - lane * 11)   # each link gets its own vertical lane
    c.setStrokeColor(colors.HexColor("#4A5568"))
    c.setLineWidth(0.9)
    c.setDash(3, 2) if dashed else c.setDash()
    p = c.beginPath()
    p.moveTo(x1, fy); p.lineTo(mid, fy); p.lineTo(mid, dy); p.lineTo(x2, dy)
    c.drawPath(p, stroke=1, fill=0)
    c.setDash()
    c.setFillColor(colors.HexColor("#4A5568"))
    c.setFont("Calibri-Bold", 8.5)
    c.drawString(x1 - 7 if left else x1 + 2, fy + 2, "*")
    c.drawString(x2 + 2 if left else x2 - 6, dy + 2, "1")


c = canvas.Canvas(os.path.join(OUTDIR, "Star_Schema.pdf"), pagesize=(W, H))
c.setTitle("Following the Aid: star schema")
c.setAuthor(s.MEMBERS)
c.setFont("Calibri-Bold", 16)
c.setFillColor(s.NAVY)
c.drawString(34, H - 38, "AidDW star schema")
c.setFont("Calibri", 9)
c.setFillColor(s.GREY)
c.drawString(34, H - 52, "SQL Server database AidDW, schema dw. Row counts after the ETL run of 6 December 2026. Amounts in USD millions.")
c.drawRightString(W - 34, H - 38, "Following the Aid  |  " + s.MEMBERS)

for t, (x, top, sub) in boxes.items():
    draw_box(c, t, x, top, sub)

link(c, "ReportingDateKey", "dw.DimDate", "DateKey", lane=0)
link(c, "CommitmentDateKey", "dw.DimDate", "DateKey", lane=1, dashed=True, dy_shift=-3)
link(c, "DonorKey", "dw.DimDonor", "DonorKey", lane=2)
link(c, "ChannelKey", "dw.DimChannel", "ChannelKey", lane=3)
link(c, "RecipientKey", "dw.DimRecipient", "RecipientKey", lane=0)
link(c, "SectorKey", "dw.DimSector", "SectorKey", lane=1)
link(c, "FlowTypeKey", "dw.DimFlowType", "FlowTypeKey", lane=2)

# legend
lx, ly = 34, 26
c.setFont("Calibri-Bold", 7.5)
for txt, col, dx in [("PK", "#C99700", 0), ("FK", None, 92), ("BK", "#6B8E23", 196)]:
    c.setFillColor(colors.HexColor(col) if col else s.ACCENT)
    c.drawString(lx + dx, ly, txt)
c.setFont("Calibri", 7.5)
c.setFillColor(colors.black)
c.drawString(lx + 13, ly, "primary / surrogate key")
c.drawString(lx + 105, ly, "foreign key to a dimension")
c.drawString(lx + 209, ly, "business key (UNIQUE, from the source)")
c.drawString(lx + 360, ly, "* ---- 1   many-to-one relationship.   Dashed line = second, inactive relationship to DimDate.   Every dimension has an Unknown member with key -1.")
c.showPage()
c.save()

import pypdfium2 as pdfium
pdf = pdfium.PdfDocument(os.path.join(OUTDIR, "Star_Schema.pdf"))
pdf[0].render(scale=2.5).to_pil().save(os.path.join(OUTDIR, "Star_Schema.png"))
print("written Star_Schema.pdf / .png")
