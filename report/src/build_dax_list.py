"""DAX measures list -> dashboard/DAX_Measures.pdf. Reads the measures from the saved Power BI model
(Key Measures.tmdl), so the document always matches the .pbix."""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docstyle as s
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TMDL = os.path.join(ROOT, "dashboard", "AidDashboard.SemanticModel", "definition", "tables", "Key Measures.tmdl")
OUT = os.path.join(ROOT, "dashboard", "DAX_Measures.pdf")

WHY = {
    "Total Disbursements": "Money actually paid out (USD million). Base of most other measures.",
    "Total Commitments": "Money promised by donors (USD million).",
    "Disbursements (constant prices)": "Disbursements without inflation, to compare years fairly.",
    "Grant Equivalent": "Part of the flows that is a real gift once loan terms are counted.",
    "Number of Activities": "Number of CRS activity lines; shows how fragmented aid is.",
    "Active Donors": "Donors that disbursed something in the current filter context.",
    "Disbursement Rate": "Disbursed / committed. A ratio written with DIVIDE so a zero denominator gives blank.",
    "Disbursement Rate Target": "Our management target (85%), used to compare actual vs target.",
    "Target Achievement": "Disbursement rate divided by the target: above 100% means the target is met.",
    "Grant Share": "Part of the money given as grants (no repayment).",
    "Loan Share": "Part of the money given as loans and other debt instruments.",
    "Climate-related Share": "Part of the money with a climate mitigation or adaptation marker of 1 or 2.",
    "Gender Equality Share": "Part of the screened money that targets gender equality (marker 1 or 2).",
    "Top 5 Donor Share": "Dependency on the five largest donors in the current selection (TOPN).",
    "Average Activity Size": "Average disbursement per activity line.",
    "Share of MENA Aid": "Selected recipient's share of all aid to the region (REMOVEFILTERS on Recipient).",
    "Disbursements Last Year": "Time intelligence: same measure one year earlier (SAMEPERIODLASTYEAR).",
    "YoY Growth %": "Time intelligence: growth compared with the previous year.",
    "Commitments Signed": "Commitments by commitment date, using the inactive relationship (USERELATIONSHIP).",
    "Selected Donor": "Name of the donor on the drill-through page.",
    "Selection Label": "Text describing the current recipient and year selection.",
}

measures, cur = [], None
for line in open(TMDL, encoding="utf-8").read().splitlines():
    m = re.match(r"^\tmeasure '?(.+?)'? =\s*(.*)$", line)
    if m:
        cur = {"name": m.group(1).replace("''", "'"), "dax": [m.group(2)] if m.group(2) else [], "fmt": "", "folder": ""}
        measures.append(cur)
        continue
    if cur is None:
        continue
    if line.startswith("\t\t\t"):
        cur["dax"].append(line[3:])
    elif line.startswith("\t\tformatString:"):
        cur["fmt"] = line.split(":", 1)[1].strip()
    elif line.startswith("\t\tdisplayFolder:"):
        cur["folder"] = line.split(":", 1)[1].strip()
    elif line.startswith("\t") and not line.startswith("\t\t"):
        cur = None

code = ParagraphStyle("code", fontName="Courier", fontSize=7.4, leading=8.8)


def dax_html(lines):
    txt = "\n".join(l for l in lines if l.strip()).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return txt.replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;")


rows = [["Measure", "DAX", "What it is for"]]
for m in measures:
    rows.append([m["name"] + "<br/><font color='#777777' size='7'>" + m["folder"][2:] + "</font>",
                 dax_html(m["dax"]), WHY.get(m["name"], "")])

story = s.header_block("DAX measures", "Table 'Key Measures' of the Power BI model AidDashboard (%d measures)" % len(measures))
story.append(Paragraph(
    "All measures live in a separate measure table and are grouped in display folders. Amounts come from "
    "'Aid Flows' (the fact table) and are in USD million. The time-intelligence measures use the reporting "
    "year through the active relationship to 'Date', which is marked as the date table (2019-2024).", s.body))
story.append(Spacer(1, 4))
t = s.table(rows, [3.4 * cm, 8.2 * cm, 5.4 * cm])
for i, m in enumerate(measures, 1):
    t._cellvalues[i][1] = Paragraph(rows[i][1], code)
story.append(t)
doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=1.9 * cm, rightMargin=1.9 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm,
                        title="Following the Aid: DAX measures", author=s.MEMBERS)
doc.build(story, onFirstPage=s.footer("DAX measures"), onLaterPages=s.footer("DAX measures"))
print("written", OUT, "-", len(measures), "measures")
