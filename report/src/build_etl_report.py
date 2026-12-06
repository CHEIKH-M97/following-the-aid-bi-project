"""2-page ETL report -> etl/ETL_Report.pdf

Screenshots are read from etl/screenshots/. Missing ones are drawn as a grey box that says which
screenshot to take, so the report can be rebuilt as soon as the images are there."""
import csv
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docstyle as s
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (Flowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(ROOT, "etl", "screenshots")
OUT = os.path.join(ROOT, "etl", "ETL_Report.pdf")


class Placeholder(Flowable):
    def __init__(self, w, h, text):
        super().__init__()
        self.width, self.height, self.text = w, h, text

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor("#F2F4F7"))
        c.setStrokeColor(colors.HexColor("#9AA5B5"))
        c.setDash(4, 3)
        c.rect(0, 0, self.width, self.height, stroke=1, fill=1)
        c.setDash()
        c.setFillColor(colors.HexColor("#5A6577"))
        c.setFont("Calibri-Bold", 9)
        c.drawCentredString(self.width / 2, self.height / 2 + 6, "Screenshot to add")
        c.setFont("Calibri", 8)
        c.drawCentredString(self.width / 2, self.height / 2 - 6, self.text)


def figure(filename, w, h, how_to, cap):
    path = os.path.join(SHOTS, filename)
    if os.path.exists(path):
        img = Image(path)
        ratio = min(w / img.imageWidth, h / img.imageHeight)
        img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
        body = img
    else:
        body = Placeholder(w, h, how_to)
    return [body, Paragraph(cap, s.caption)]


rec = list(csv.DictReader(open(os.path.join(HERE, "_reconciliation.csv"), encoding="utf-8-sig")))
rec.sort(key=lambda r: r["PackageName"])  # stable: keeps the order of steps inside a package
from datetime import datetime
run_start = datetime.strptime(rec[0]["StartedAt"], "%m/%d/%Y %I:%M:%S %p")
n = lambda v: "{:,}".format(int(v))

story = s.header_block("ETL report", "Loading the OECD CRS files into the AidDW warehouse with SSIS")

# ------------------------------------------------------------------ 1. organisation
story.append(Paragraph("1. How the ETL is organised", s.h1))
story.append(Paragraph(
    "The SSIS project <b>AidETL</b> (Visual Studio 2022, target SQL Server 2025) has ten packages. <b>00_Master</b> runs "
    "them in order: staging first, then the code lists, the cleaning step, the five dimensions and finally the fact table. "
    "Two project parameters (<i>ServerName</i>, <i>DataRawFolder</i>) hold everything that depends on the machine. Every "
    "data flow counts its rows with Row Count transformations and writes them to <b>etl.LoadLog</b> with an Execute SQL "
    "Task, which gives us the reconciliation table in section 3.", s.body))
pk = [["Package", "What it does", "Main SSIS components"],
      ["01_Load_Staging", "Loops over the six 'CRS yyyy data.txt' files and lands every line as text in stg.CRS_Raw.",
       "Foreach Loop (file enumerator), Flat File Source with error output, Data Conversion, Derived Column"],
      ["02_Load_Lookups", "Reads 9 ranges of the OECD workbook DAC-CRS-CODES.xlsx (our second source) into stg.Lkp_* tables.",
       "Excel Source, Conditional Split (drops heading and blank rows), Derived Column"],
      ["03_Clean_Staging", "Keeps MENA rows, applies the cleaning rules, converts the types, removes exact duplicates.",
       "Conditional Split, Derived Column with error output, Execute SQL (ROW_NUMBER de-duplication)"],
      ["04 to 08", "One package per dimension. Inserts only members that are not in the dimension yet.",
       "Lookup on the business key (no-match output = new member), Lookup on the code lists, Derived Column"],
      ["09_Load_FactAidFlow", "Replaces business codes by surrogate keys and loads dw.FactAidFlow.",
       "6 Lookups (ignore failure), Derived Column (unknown member -1), OLE DB Destination (fast load)"]]
story.append(s.table(pk, [3.3 * cm, 7.0 * cm, 6.7 * cm]))
story.append(Spacer(1, 6))

FW, FH = 8.4 * cm, 5.4 * cm
grid = [[figure("01_master_control_flow.png", FW, FH, "00_Master.dtsx, Control Flow tab, after a run",
                "Figure 1. Control flow of 00_Master"),
         figure("02_staging_data_flow.png", FW, FH, "01_Load_Staging.dtsx, Data Flow tab (design view)",
                "Figure 2. Staging data flow (runs once per file inside the Foreach loop; per-file row counts in section 3)")],
        [figure("03_clean_data_flow.png", FW, FH, "03_Clean_Staging.dtsx, Data Flow tab (design view)",
                "Figure 3. Cleaning data flow: scope split, conversion, error output (row counts in section 3)"),
         figure("04_fact_data_flow.png", FW, FH, "09_Load_FactAidFlow.dtsx, Data Flow tab (design view)",
                "Figure 4. Fact data flow: six surrogate-key lookups, unknown member -1")]]
t = Table(grid, colWidths=[8.6 * cm, 8.6 * cm])
t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
story.append(t)
story.append(PageBreak())

# ------------------------------------------------------------------ 2. cleaning rules
story.append(Paragraph("2. Cleaning rules", s.h1))
rules = [["#", "What we found in the data (profiling)", "Rule applied", "Where"],
         ["1", "The files cover the whole world (2.15 M rows), we study MENA only.",
          "Rows outside Middle East / North of Sahara are filtered out.", "03, Conditional Split"],
         ["2", "Multilateral inflows (Bi_Multi = 2) would be counted twice.",
          "Excluded (0 rows in our scope, rule kept for correctness).", "03, Conditional Split"],
         ["3", "134 MENA rows are exact copies of another row.", "Exact duplicates removed with ROW_NUMBER().", "03, Execute SQL"],
         ["4", "Leading/trailing spaces in names and ids.", "TRIM on every text column.", "03, Derived Column"],
         ["5", "Blank amounts (20-29% of commitments, 4-8% of disbursements).",
          "Blank -> 0 plus a flag column. Negative amounts kept (repayments).",
          "03, Derived Column"],
         ["6", "Dates stored as text; 1-8% blank commitment dates.",
          "Converted to DATE, blank -> NULL, fact uses the Unknown date (-1).", "03 and 09"],
         ["7", "Policy markers blank for 21-40% of rows.", "Blank -> NULL = not screened (0 means not targeted).",
          "03, Derived Column"],
         ["8", "Missing agency, channel, aid type, income group, title.",
          "Default labels; a missing title takes the short description.", "03, Derived Column"],
         ["9", "Sector names carry a numbering prefix ('I.5.a. Government...').",
          "Prefix moved to SectorGroupCode; pillar from its Roman numeral. A blank sector code is rebuilt from the purpose code (99810 -> 998).", "03 and 06"],
         ["10", "Aid type, finance type, category are only codes.",
          "Labels added from the OECD workbook with Lookups.", "02 and 07"],
         ["11", "CrsID is not unique.",
          "Not used as a key; surrogate keys everywhere.", "03-09"],
         ["12", "Values that cannot be converted.",
          "Error output -> stg.CRS_Reject (0 rows in the last run).", "01 and 03"],
         ["13", "44 titles with broken HTML entities (&amp;quot, &amp;#34,), Excel errors (#NAME?) or just '-'.",
          "Entities repaired; error values and '-' treated as a missing title.", "03, Derived Column"]]
story.append(s.table(rules, [0.6 * cm, 6.3 * cm, 7.3 * cm, 2.8 * cm]))

# ------------------------------------------------------------------ 3. reconciliation
story.append(Paragraph("3. Row-count reconciliation (run %s, %s)" % (rec[0]["RunID"], run_start.strftime("%d %B %Y, %H:%M")), s.h1))
rows = [["Package / step", "Target table", "Read", "Loaded", "Rejected", "Filtered out", "Check"]]
look = [r for r in rec if r["PackageName"] == "02_Load_Lookups"]
for r in rec:
    if r["PackageName"] == "02_Load_Lookups":
        if r is look[0]:
            rows.append(["02 - Excel code lists (%d ranges)" % len(look), "stg.Lkp_*", n(sum(int(x["RowsRead"]) for x in look)),
                         n(sum(int(x["RowsInserted"]) for x in look)), "0", n(sum(int(x["RowsFilteredOut"]) for x in look)),
                         "OK" if all(x["Difference"] == "0" for x in look) else "check"])
        continue
    step = r["PackageName"][:2] + " - " + r["StepName"]
    rows.append([step, r["TargetTable"], n(r["RowsRead"]), n(r["RowsInserted"]), n(r["RowsRejected"]), n(r["RowsFilteredOut"]),
                 "OK" if r["Difference"] == "0" else "check"])
story.append(s.table(rows, [5.6 * cm, 3.0 * cm, 1.8 * cm, 1.8 * cm, 1.5 * cm, 1.9 * cm, 1.4 * cm]))
story.append(Paragraph("Check = OK when Read = Loaded + Rejected + Filtered out (column Difference of etl.vw_RowReconciliation).", s.caption))

# ------------------------------------------------------------------ 4. notes
story.append(KeepTogether([
    Paragraph("4. Re-running and error handling", s.h1),
    *s.bullets([
        "<b>Re-runnable.</b> Each package empties its target first (TRUNCATE for staging and the fact, etl.usp_ResetWarehouse "
        "for the dimensions, because TRUNCATE is not allowed on tables referenced by foreign keys). We ran 00_Master twice: "
        "both gave the same row counts.",
        "<b>Unknown members.</b> Every dimension has a row with key -1. A fact row whose code is not found keeps its amounts "
        "and points to -1, so no money is lost. In the last run only the commitment date needed it (5,641 rows).",
        "<b>A problem we hit.</b> We first removed duplicates with a Sort transformation. On our 8 GB laptop it spilled more "
        "than 1 GB to disk and stalled, so this step is now done in SQL with ROW_NUMBER (a few seconds).",
        "<b>Profiling surprise.</b> Our first Python count of the 2024 file found 16 extra lines: six records contain line "
        "breaks inside a text field. SSIS splits rows on CR+LF only and reads them correctly (370,248 rows).",
    ])]))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=1.9 * cm, rightMargin=1.9 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm,
                        title="Following the Aid: ETL report", author=s.MEMBERS)
doc.build(story, onFirstPage=s.footer("ETL report"), onLaterPages=s.footer("ETL report"))
print("written", OUT)
