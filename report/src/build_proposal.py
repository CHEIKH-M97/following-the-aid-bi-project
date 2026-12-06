"""Builds report/Phase1_Use_Case_Proposal.pdf (2-3 pages, A4).

Edit TITLE / MEMBERS below, then run:  python build_proposal.py
Requires: reportlab
"""
import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

# ---------------------------------------------------------------- settings
TITLE = "Following the Aid"
SUBTITLE = "A BI solution for development finance to Tunisia and the MENA region, 2019–2024"
MEMBERS = "Group members: Yessin Cheikhrouhou, Nour Douzi"
COURSE = "Data Warehouse &amp; BI Project, 2026/27, Phase 1: Use Case and Business Understanding"
DATE = "December 2026"

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "Phase1_Use_Case_Proposal.pdf")

# ---------------------------------------------------------------- fonts & styles
FONT_DIR = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("Calibri", os.path.join(FONT_DIR, "calibri.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Bold", os.path.join(FONT_DIR, "calibrib.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Italic", os.path.join(FONT_DIR, "calibrii.ttf")))
pdfmetrics.registerFontFamily("Calibri", normal="Calibri", bold="Calibri-Bold", italic="Calibri-Italic",
                              boldItalic="Calibri-Bold")

NAVY = colors.HexColor("#1F3A5F")
ACCENT = colors.HexColor("#2F6FDE")
LIGHT = colors.HexColor("#EAF0F8")
GRID = colors.HexColor("#B8C4D6")

body = ParagraphStyle("body", fontName="Calibri", fontSize=10, leading=13, spaceAfter=4)
small = ParagraphStyle("small", parent=body, fontSize=8.6, leading=10.6, spaceAfter=0)
small_b = ParagraphStyle("small_b", parent=small, fontName="Calibri-Bold", textColor=colors.white)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=1.5)
h1 = ParagraphStyle("h1", fontName="Calibri-Bold", fontSize=12.5, leading=15, textColor=NAVY,
                    spaceBefore=8, spaceAfter=4)
title_s = ParagraphStyle("title", fontName="Calibri-Bold", fontSize=22, leading=26, textColor=NAVY,
                         alignment=TA_CENTER, spaceAfter=2)
subtitle_s = ParagraphStyle("subtitle", fontName="Calibri", fontSize=12, leading=15, textColor=ACCENT,
                            alignment=TA_CENTER, spaceAfter=6)
meta_s = ParagraphStyle("meta", fontName="Calibri", fontSize=9.5, leading=12, textColor=colors.HexColor("#555555"),
                        alignment=TA_CENTER)


def bullets(items, style=bullet):
    return [Paragraph(t, style, bulletText="\u2022") for t in items]


def table(rows, widths, header_bg=NAVY, zebra=True):
    data = [[Paragraph(c, small_b) for c in rows[0]]] + [[Paragraph(c, small) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if zebra:
        for i in range(2, len(data), 2):
            style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
    t.setStyle(TableStyle(style))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Calibri", 8)
    canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(2 * cm, 1.2 * cm, "Following the Aid: Phase 1 Use Case Proposal")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


# ---------------------------------------------------------------- content
story = [
    Paragraph(TITLE, title_s),
    Paragraph(SUBTITLE, subtitle_s),
    Paragraph(COURSE, meta_s),
    Paragraph(f"{MEMBERS}<br/>{DATE}", meta_s),
    Spacer(1, 8),
]

# 1. Industry, organisation, problem
story += [
    Paragraph("1. Industry, organization and business problem", h1),
    Paragraph(
        "<b>Industry.</b> International development finance: Official Development Assistance (ODA) and other "
        "official flows that donor governments, multilateral banks and agencies provide to developing countries "
        "as grants, concessional loans and private-sector instruments.", body),
    Paragraph(
        "<b>Organization (target user).</b> An aid-coordination unit of the Tunisian government, of the kind run by "
        "the Ministry of Economy and Planning, which has to monitor every external partner, align funding with "
        "national priorities and report on results. Donor country offices and analysts working on Tunisia are "
        "secondary users.", body),
    Paragraph(
        "<b>Business problem.</b> Tunisia receives about <b>USD 2.5 billion per year</b> through about 2,600 "
        "reported activities from dozens of bilateral and multilateral donors. This information exists only in raw OECD files of "
        "300,000 to 400,000 rows per year, coded with numeric and alphanumeric classifications. Today the unit "
        "cannot quickly answer basic management questions:", body),
]
story += bullets([
    "Who funds what, and how dependent is Tunisia on a few large donors?",
    "How much of what donors <i>commit</i> is actually <i>disbursed</i>?",
    "Is aid shifting from grants to loans, which raises debt-sustainability concerns?",
    "Does funding follow national priorities (climate resilience, gender equality, employment)?",
    "How does Tunisia compare with its regional peers (Morocco, Egypt, Jordan, Lebanon...)?",
])
story.append(Paragraph(
    "<b>Proposed solution.</b> A data warehouse (SQL Server star schema) loaded by SSIS from the official OECD "
    "files, and Power BI dashboards that turn these flows into KPIs, trends and peer comparisons. Decision "
    "makers can then negotiate with donors, spot under-disbursing programs and rebalance the sector mix.", body))

# 2. Data source
story += [
    Paragraph("2. Data source", h1),
    table([
        ["Item", "Description"],
        ["Origin", "OECD Development Assistance Committee (DAC), <b>Creditor Reporting System (CRS)</b>: the official, "
                   "public, activity-level database of aid flows. Yearly bulk files downloaded from "
                   "webfs-dcd.oecd.org (OECD Data Explorer, release of October 2026)."],
        ["Files", "6 raw text files, <b>CRS 2019 data.txt ... CRS 2024 data.txt</b>: pipe ( | ) delimited, "
                  "double-quote qualified, UTF-8, 102 columns each, <b>2.3 GB</b> in total. A second source, the "
                  "<b>OECD CRS codebook</b> (Excel), provides the code lists (aid types, finance types, channels, "
                  "policy markers) used as lookup tables."],
        ["Size", "<b>2,151,930 rows</b> worldwide. Analytical scope: recipients in the <b>Middle East and North of "
                 "Sahara</b> regions (14 recipients, about 110 donors), <b>164,081 rows</b>, of which 15,859 for "
                 "Tunisia."],
        ["Period", "Reporting years <b>2019 to 2024</b> (six full years: pre-COVID baseline, crisis years, recovery). "
                   "Daily commitment dates are available for about 95% of rows."],
        ["Main fields", "Donor / agency, recipient / region / income group, sector / purpose, flow type, finance and "
                        "aid type, channel of delivery, commitment and disbursement amounts (current and constant "
                        "USD millions), grant equivalent, commitment / start / completion dates, policy markers "
                        "(gender, environment, climate mitigation and adaptation, biodiversity, nutrition...), "
                        "project titles and descriptions."],
        ["Why it needs ETL", "Amounts in USD millions; 134 exact duplicate rows in our scope; 6 records in the 2024 "
                             "file with line breaks inside a text field (and one NUL character); CrsID not unique; 20-29% blank commitments; 37-52% blank start and "
                             "completion dates; 21-40% blank policy markers; codes without labels; leading and "
                             "trailing spaces; multilateral outflow rows (Bi_Multi = 2) that must be excluded to "
                             "avoid double counting."],
    ], [3.0 * cm, 14.0 * cm]),
]

# 3. Analytical questions
story += [Paragraph("3. Analytical questions", h1)]
questions = [
    "How much aid did Tunisia receive each year from 2019 to 2024 (committed vs. disbursed), and what is the trend?",
    "Which donors provide the most aid to Tunisia, and how concentrated is the funding (share of the top 5 donors)?",
    "Which sectors receive the most aid, and how did the sector mix change between 2019 and 2024?",
    "How did COVID-19 affect aid volumes and priorities in 2020-2021 compared with the 2019 baseline?",
    "What share of aid comes as grants vs. loans vs. other official flows, and is Tunisia's aid becoming more loan-based?",
    "What is the disbursement rate (disbursed / committed) by donor and by sector, and which donors under-disburse?",
    "How does Tunisia compare with MENA peers (Morocco, Egypt, Jordan, Lebanon...) in total aid and in its share of regional aid?",
    "What share of aid targets climate change (mitigation and adaptation) and gender equality?",
    "Through which channels is aid delivered (public sector, NGOs and civil society, multilateral agencies)?",
    "What is the balance between bilateral donors (countries) and multilateral institutions (EU, World Bank, IsDB...)?",
    "How fragmented is aid: how many active donors and activities, and what is the average activity size?",
    "In which months or quarters are most new commitments signed, and is there a seasonal pattern?",
]
q_rows = [["#", "Analytical question"]] + [[str(i), q] for i, q in enumerate(questions, 1)]
story.append(table(q_rows, [0.8 * cm, 16.2 * cm]))

# 4. KPIs
kpis = [
    ["KPI", "Formula", "Unit", "What a good value looks like"],
    ["Total Disbursements", "SUM(USD_Disbursement)", "USD M",
     "Stable or growing; 2019-2024 baseline is about USD 2.5 B / year for Tunisia"],
    ["Total Commitments", "SUM(USD_Commitment)", "USD M", "Healthy pipeline: at least equal to disbursements"],
    ["Disbursement Rate", "Total Disbursements / Total Commitments", "%",
     "Target 85% or more (Tunisia 2019-2024 baseline: about 91%)"],
    ["YoY Disbursement Growth", "(Disb<sub>Y</sub> - Disb<sub>Y-1</sub>) / Disb<sub>Y-1</sub>", "%",
     "0% or more; a strong drop signals donor disengagement"],
    ["Grant Share", "Disbursements where Flow = ODA Grants / Total Disbursements", "%",
     "Higher is better for debt sustainability; target 70% or more"],
    ["Loan Share", "(ODA Loans + Other Official Flows) / Total Disbursements", "%",
     "Lower is better; alert if above 30%"],
    ["Climate-related Share", "Disbursements with ClimateMitigation or ClimateAdaptation marker 1-2 / Total Disbursements",
     "%", "Target 25% or more, rising over time"],
    ["Gender Equality Share", "Disbursements with Gender marker 1-2 / Disbursements screened for gender", "%",
     "Target 40% or more"],
    ["Top-5 Donor Concentration", "Disbursements of the 5 largest donors / Total Disbursements", "%",
     "Lower = more diversified; target 60% or less"],
    ["Active Donors", "DISTINCTCOUNT(Donor) with disbursement > 0", "count",
     "Stable or growing; a falling count means a narrower partner base"],
    ["Average Activity Size", "Total Disbursements / Number of activities", "USD M",
     "Larger means less fragmented aid (lower coordination cost)"],
    ["Share of MENA Aid", "Tunisia Disbursements / MENA Disbursements", "%",
     "Benchmark vs. peers; 2019-2024 baseline about 6%"],
]
story += [
    Paragraph("4. Key Performance Indicators", h1),
    Paragraph("Twelve KPIs computed from the fact table. Targets are management targets set for this project, so each "
              "KPI can be shown as actual vs. target (for example, Disbursement Rate 91% vs. target 85% gives 107% "
              "achievement).", body),
    table(kpis, [3.4 * cm, 6.3 * cm, 1.3 * cm, 6.0 * cm]),
]

# 5. Planned approach
story += [
    KeepTogether([
        Paragraph("5. Planned BI solution (overview)", h1),
        Paragraph(
            "<b>Star schema.</b> Fact table <b>FactAidFlow</b> at the grain of <i>one CRS activity record per "
            "reporting year</i> (measures: commitment, disbursement, received, grant equivalent in current and "
            "constant USD, activity count). Dimensions with surrogate keys: <b>DimDate</b> (Year &gt; Quarter &gt; "
            "Month &gt; Day), <b>DimDonor</b> (Donor &gt; Agency, donor type), <b>DimRecipient</b> (Region &gt; "
            "Recipient, income group), <b>DimSector</b> (Sector &gt; Purpose), <b>DimFlowType</b> (Category &gt; "
            "Flow &gt; Finance type &gt; Aid type) and <b>DimChannel</b>.", body),
        Paragraph(
            "<b>Tools.</b> SQL Server 2025 and SSMS (staging and warehouse), SSIS in Visual Studio 2022 (one data "
            "flow per dimension and one for the fact table, re-runnable with truncate-and-load and row-count "
            "reconciliation), Power BI Desktop with DAX (Executive Summary, Deep Dive, MENA map and drill-through).",
            body),
    ])
]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm,
                        bottomMargin=1.8 * cm, title="Following the Aid: Phase 1 Use Case Proposal",
                        author="BI Project Group", subject="Data Warehouse & BI Project, Phase 1")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("written", OUT)
