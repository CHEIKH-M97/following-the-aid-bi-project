"""One-page measure definitions -> dw_design/Measure_Definitions.pdf"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
import docstyle as s

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "dw_design", "Measure_Definitions.pdf")
base = dict(l.strip().split("=") for l in open(os.path.join(HERE, "_tunisia_baseline.txt"), encoding="utf-8-sig") if "=" in l)
f1 = lambda k: "{:,.1f}".format(float(base[k]))
pct = lambda k: f1(k) + "%"

rows = [
    ["Measure", "How it is calculated", "Unit", "Business purpose", "Tunisia 2019-24"],
    ["Total Disbursements", "SUM(FactAidFlow[DisbursementUSDm])", "USD M", "Money actually paid out. Our main volume measure.", f1("TotalDisb")],
    ["Total Commitments", "SUM(FactAidFlow[CommitmentUSDm])", "USD M", "Money promised: the pipeline of future aid.", f1("TotalCommit")],
    ["Disbursements (constant prices)", "SUM(FactAidFlow[DisbursementConstUSDm])", "USD M", "Compare years without the effect of inflation and exchange rates.", f1("DisbConst")],
    ["Grant Equivalent", "SUM(FactAidFlow[GrantEquivalentUSDm])", "USD M", "How much of the money is a real gift once loan terms are taken into account.", f1("GrantEq")],
    ["Number of Activities", "COUNTROWS(FactAidFlow)", "count", "Workload for the coordination unit; with the next measure, shows fragmentation.", "{:,.0f}".format(float(base["Activities"]))],
    ["Active Donors", "DISTINCTCOUNT of DonorCode where disbursement &gt; 0", "count", "Size of the partner base. A falling number means more dependency.", "{:,.0f}".format(float(base["ActiveDonors"]))],
    ["Disbursement Rate", "DIVIDE([Total Disbursements], [Total Commitments])", "%", "Do promises turn into money? Target 85%.", pct("DisbRate")],
    ["YoY Disbursement Growth", "DIVIDE([Total Disbursements] - same measure for the previous year (SAMEPERIODLASTYEAR), previous year)", "%", "Is aid growing or shrinking? (time-intelligence measure)", pct("YoY2024") + " (2024)"],
    ["Grant Share", "DIVIDE(disbursements with FinancingInstrument = Grant, [Total Disbursements])", "%", "Debt sustainability: grants do not have to be repaid. Target 70%.", pct("GrantShare")],
    ["Loan Share", "DIVIDE(disbursements of debt and mezzanine instruments, [Total Disbursements])", "%", "Share of aid that adds to the country's debt. Alert above 30%.", pct("LoanShare")],
    ["Climate-related Share", "DIVIDE(disbursements with climate mitigation or adaptation marker 1 or 2, [Total Disbursements])", "%", "Is aid following the climate priority? Target 25%.", pct("ClimateShare")],
    ["Gender Equality Share", "DIVIDE(disbursements with gender marker 1 or 2, disbursements screened for gender)", "%", "Is gender equality mainstreamed? Target 40%.", pct("GenderShare")],
    ["Top-5 Donor Concentration", "DIVIDE(disbursements of the 5 largest donors (TOPN), [Total Disbursements])", "%", "Dependency on a few partners. Target 60% or less.", pct("Top5Share")],
    ["Average Activity Size", "DIVIDE([Total Disbursements], [Number of Activities])", "USD M", "Small average = many small projects = high coordination cost.", "{:,.2f}".format(float(base["AvgActivity"]))],
    ["Share of MENA Aid", "DIVIDE([Total Disbursements], [Total Disbursements] with ALL(DimRecipient))", "%", "Tunisia's weight compared with its regional peers.", pct("ShareMENA")],
]

story = s.header_block("Measure definitions", "Measures of dw.FactAidFlow used in the Power BI report")
story.append(Paragraph(
    "All amounts are in <b>millions of US dollars</b> (as published by the OECD) and, unless said otherwise, at current "
    "prices. The last column shows the value for Tunisia over 2019-2024, calculated on the loaded warehouse "
    "(163,947 fact rows). Ratios use DIVIDE so that an empty denominator gives a blank instead of an error.", s.body))
story.append(Spacer(1, 4))
story.append(s.table(rows, [3.0 * cm, 6.3 * cm, 1.35 * cm, 4.15 * cm, 2.2 * cm]))
story.append(Spacer(1, 6))
story.append(Paragraph(
    "<b>Note on dates.</b> Measures follow the <i>reporting year</i> (active relationship ReportingDateKey to DimDate). "
    "For the seasonality question we switch to the commitment date with USERELATIONSHIP on CommitmentDateKey.", s.small))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=1.9 * cm, rightMargin=1.9 * cm, topMargin=1.5 * cm, bottomMargin=1.7 * cm,
                        title="Following the Aid: measure definitions", author=s.MEMBERS)
doc.build(story, onFirstPage=s.footer("measure definitions"), onLaterPages=s.footer("measure definitions"))
print("written", OUT)
