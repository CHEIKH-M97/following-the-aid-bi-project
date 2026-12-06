"""Phase 4 insights report -> report/Phase4_Insights_Report.pdf (4-6 pages).
All figures come from report/src/insights_queries.sql (results in _insights_numbers.txt)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docstyle as s
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(ROOT, "report", "figures")
OUT = os.path.join(ROOT, "report", "Phase4_Insights_Report.pdf")
P = lambda t: Paragraph(t, s.body)
H = lambda t: Paragraph(t, s.h1)
H2 = lambda t: Paragraph(t, s.h2) if hasattr(s, "h2") else Paragraph("<b>" + t + "</b>", s.body)


def figure(name, width_cm, caption):
    img = Image(os.path.join(FIG, name))
    ratio = width_cm * cm / img.imageWidth
    img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
    return KeepTogether([img, Paragraph(caption, s.caption)])


story = s.header_block("Insights report", "What the data warehouse tells us about aid to Tunisia and the MENA region, 2019-2024")

# ------------------------------------------------------------------ 1
story += [H("1. Context"), P(
    "Our warehouse holds 163,947 aid records from the OECD Creditor Reporting System for the 14 recipients of the "
    "Middle East and North Africa region (2019-2024). Donors disbursed <b>USD 250.6 billion</b> to the region over "
    "the six years, of which <b>USD 15.2 billion (6.1%) went to Tunisia</b>, our focus country. All amounts below are "
    "in current US dollars unless we say otherwise. Each section answers one or more of the twelve questions of our "
    "proposal (Q1 to Q12) and points to the dashboard page where the result can be checked.")]

kpi = [["KPI (Tunisia, 2019-2024)", "Actual", "Target", "Verdict"],
       ["Disbursement rate (disbursed / committed)", "90.8%", "85% or more", "met"],
       ["Grant share", "32.5%", "70% or more", "far below"],
       ["Loan share (debt + mezzanine)", "67.0%", "30% or less", "far above"],
       ["Climate-related share", "13.9%", "25% or more", "below, but best in MENA"],
       ["Gender equality share (of screened aid)", "36.9%", "40% or more", "slightly below"],
       ["Top-5 donor concentration", "62.3%", "60% or less", "slightly above"],
       ["YoY growth of disbursements, 2024", "-2.3%", "0% or more", "small decline"]]
story += [Spacer(1, 2), s.table(kpi, [7.2 * cm, 2.2 * cm, 3.2 * cm, 4.4 * cm]),
          Paragraph("Table 1. Our KPIs against the targets set in the proposal (Overview page, Recipient = Tunisia).", s.caption)]

# ------------------------------------------------------------------ 2
story += [H("2. Key findings")]
story += [P(
    "<b>Aid is stable, but the pipeline is drying up (Q1, Q4).</b> Disbursements to Tunisia stayed close to USD 2.5 "
    "billion every year, from 2.27 bn in 2019 to 2.60 bn in 2024. At constant prices the picture is flatter still "
    "(2.55 bn in 2019, 2.60 bn in 2024). What changed is commitments: they fell from <b>3.38 bn in 2020 to 2.28 bn "
    "in 2024 (-33%)</b>. Because disbursements kept going, the yearly disbursement rate went above 100% in 2021, "
    "2023 and 2024 (102%, 109% and 114%): Tunisia is spending money promised in earlier years faster than new money is promised. "
    "Unless new commitments pick up, disbursements will fall in the next years. This matters more than the good "
    "overall disbursement rate (90.8%) suggests.")]
story += [P(
    "<b>COVID moved money towards social sectors (Q3, Q4).</b> Before COVID (2019) almost half of the aid (47.5%) "
    "went to economic infrastructure such as energy and transport. During 2020-2021 social infrastructure became the "
    "largest pillar (USD 1.16 bn a year against 0.68 bn in 2019), health and COVID-related spending went from USD 11 "
    "million in 2019 to 152 million in 2021, and general budget support almost tripled. The shift did not reverse "
    "after the crisis: in 2024 social infrastructure is still the largest pillar (38.8%), production sectors "
    "(agriculture, industry, trade) grew from 5.8% to 26.7%, and economic infrastructure fell to 18.2%.")]
story += [P(
    "<b>Two thirds of the money has to be paid back (Q5).</b> Grants were only 28% to 42% of Tunisia's disbursements "
    "in every year of the period; the rest were loans and other debt instruments. Over six years Tunisia received USD "
    "5.1 bn of concessional ODA loans and another 5.0 bn of non-concessional 'other official flows', against 4.9 bn "
    "of ODA grants. In the region this is unusual: Jordan receives 57% as grants, Lebanon 84%, while only Egypt "
    "(28%) and Morocco (18%) rely more on loans. With Tunisia's public debt already high, this is the most important "
    "result of our analysis.")]
story += [figure("dash_overview.png", 15.5,
                 "Figure 1. Overview page of the dashboard (all MENA recipients): KPI cards, disbursed vs committed per year, "
                 "largest recipients, instruments and donor types.")]
story += [P(
    "<b>A few big partners, and some of them are slow (Q2, Q6, Q10).</b> The EU institutions (20.3%), Germany "
    "(13.7%), the World Bank's IBRD (12.6%), France (8.6%) and the Islamic Development Bank (7.2%) provide 62.3% of "
    "all aid to Tunisia. Bilateral DAC countries and the EU together account for 58%, multilateral development banks "
    "for 31% and Arab and OPEC funds for 4.5%. The banks are also the slowest to pay out: the Islamic Development "
    "Bank disbursed only 56% of what it committed over the period, the EBRD 58% and the IBRD 75%, while the EU "
    "(112%) and the United States (114%) paid out more than their new commitments.")]
story += [figure("dash_deepdive.png", 15.5,
                 "Figure 2. Deep dive page: donor ranking with disbursement rate and grant share, instrument mix per year, "
                 "sectors, commitment months and channels of delivery.")]
story += [P(
    "<b>Aid is very fragmented (Q11) and goes through the government (Q9).</b> Tunisia deals with 91 donors and "
    "15,818 activity lines in six years; the average line is worth only USD 0.96 million, against 2.96 million in "
    "Egypt and 1.48 million in Morocco. Each of these lines has to be followed by the administration. 80% of the money "
    "is channelled through public sector institutions, 7% through the private sector and less than 3% through NGOs "
    "and civil society.")]
story += [P(
    "<b>Tunisia compared with its neighbours (Q7, Q8).</b> Tunisia is the 7th recipient of the region with 6.1% of "
    "the aid, far behind the crisis countries Syria (21.8%) and Egypt (20.9%), and behind Morocco (10.8%), which "
    "receives almost twice as much. Tunisia has the highest share of climate-related aid of the region (13.9%, "
    "Morocco 12.7%, Jordan 10.0%), but its gender equality share (36.9%) is lower than Morocco (45.2%) and Lebanon "
    "(52.5%).")]
story += [figure("dash_peers.png", 15.5,
                 "Figure 3. 'Tunisia vs peers' page: recipient comparison table, disbursements per sub-region, grant share "
                 "and climate-related share by recipient.")]
story += [P(
    "<b>Commitment dates say more about reporting than about signing (Q12).</b> 58% of the commitments of the region "
    "are dated in December and 48% of the records carry exactly 31 December as commitment date. January comes "
    "second (17.5%). This is a reporting habit of some donors (they record the end of their fiscal year), so the "
    "commitment date cannot be used to plan when new agreements are signed.")]

# ------------------------------------------------------------------ 3
story += [H("3. Recommendations")]
recs = [
    "<b>Negotiate for more grants and concessional terms.</b> With 67% of aid given as debt, the coordination unit "
    "should ask the largest lenders (IBRD, AfDB, IsDB, France) to blend grants into new operations, and prefer "
    "partners that give grants (EU, United States, Germany's grant agencies) for social projects. The Grant share "
    "KPI should be followed every year against the 70% target.",
    "<b>Rebuild the pipeline of new commitments.</b> Commitments fell by a third since 2020 while old commitments "
    "are being used up. Tunisia should prepare a list of ready projects and discuss it with the top five donors, who "
    "make 62% of the money, before the disbursement level starts to drop.",
    "<b>Speed up the slow portfolios.</b> Joint portfolio reviews with the Islamic Development Bank, the EBRD and "
    "the IBRD (56-75% disbursement) would identify blocked projects; the 'Disb. rate' column of the donor ranking "
    "shows where to start.",
    "<b>Diversify partners.</b> Arab and OPEC funds (4.5%), Japan (4.9%) and the Gulf countries give comparatively "
    "little to Tunisia but are large donors elsewhere in the region (in the whole region Saudi Arabia even disbursed more than it committed). "
    "Bringing them in would lower the dependency on the top five.",
    "<b>Use the climate advantage.</b> Tunisia already leads the region on climate-related aid. Preparing bankable "
    "adaptation and renewable energy projects could attract more of the climate funds (Green Climate Fund, Climate "
    "Investment Funds), which today give very little to the region.",
    "<b>Mainstream gender in new projects.</b> Reaching the 40% target means about 45 million dollars a year more "
    "of screened aid with a gender objective (out of 1.44 billion screened each year). Morocco (45%) shows it is possible with the same donors.",
    "<b>Reduce fragmentation.</b> 15,818 small activity lines are costly to follow. Pooled funds, sector budget "
    "support and donor coordination groups by sector would reduce the workload of the administration.",
]
story += s.bullets(recs)

# ------------------------------------------------------------------ 4
story += [KeepTogether([H("4. Limitations and future improvements"), P("<b>Limitations of the data.</b>")] + s.bullets([
    "The CRS is reported by donors, not by Tunisia: projects that donors do not report, or report late, are missing, "
    "and 2024 figures may still be revised.",
    "Amounts are gross. Loan repayments are not subtracted (the 'received' column is incomplete), so the real net "
    "transfer to Tunisia is lower than the disbursements we show.",
    "Values are in current US dollars, so exchange rates affect the trend; we added constant-price measures to check "
    "it.",
    "Commitment dates are partly a reporting convention (31 December) and 3.4% of the records have none.",
    "Policy markers (gender, climate) are scored by the donors themselves and 21-40% of the records are not "
    "screened.",
]))]
story += [P("<b>Limitations of our solution.</b>")]
story += s.bullets([
    "The ETL reloads everything each time (truncate and load). This is fine for six yearly files but would not scale "
    "to the full CRS since 1973.",
    "Dimensions keep only the latest name of a donor or sector (type 1). A history of name changes is not kept.",
    "The warehouse runs on a laptop with 8 GB of memory, which made some loads slow; there is no scheduled refresh.",
])
story += [P("<b>Future improvements.</b>")]
story += s.bullets([
    "Incremental loading by reporting year and a SQL Server Agent job to refresh the warehouse automatically.",
    "Add population and GDP from the World Bank to compare recipients per capita and as a share of GDP.",
    "Load loan repayments and IATI planned disbursements to show net flows and the expected pipeline.",
    "Publish the report to the Power BI service with row-level security for each ministry.",
])

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.5 * cm, bottomMargin=1.7 * cm,
                        title="Following the Aid: insights report", author=s.MEMBERS)
doc.build(story, onFirstPage=s.footer("insights report"), onLaterPages=s.footer("insights report"))
print("written", OUT)
