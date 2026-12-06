"""Writes the report pages (PBIR) of AidDashboard.pbip. Run with Power BI Desktop closed.
Usage: python build_report.py"""
import json
import os
import shutil
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(os.path.dirname(HERE), "AidDashboard.Report", "definition")
PAGES = os.path.join(REPORT, "pages")
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
W, H = 1280, 720

NAVY, BLUE, TEAL, AMBER, CORAL, GREY = "#1F3A5F", "#2F6FDE", "#2A9D8F", "#E9A23B", "#E76F51", "#8A94A6"
BG, CARD, LINE = "#F2F4F8", "#FFFFFF", "#D9DEE7"
MEAS = "Key Measures"


def uid():
    return uuid.uuid4().hex[:20]


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def text(s):
    return lit("'" + s.replace("'", "''") + "'")


def color(hexc):
    return {"solid": {"color": lit("'" + hexc + "'")}}


def col_field(table, col):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def meas_field(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": MEAS}}, "Property": name}}


def col(table, c, label=None, active=False):
    p = {"field": col_field(table, c), "queryRef": table + "." + c, "nativeQueryRef": c}
    if active:
        p["active"] = True
    if label:
        p["displayName"] = label
    return p


def meas(name, label=None):
    p = {"field": meas_field(name), "queryRef": MEAS + "." + name, "nativeQueryRef": name}
    if label:
        p["displayName"] = label
    return p


def container(title=None, border=True):
    o = {"background": [{"properties": {"show": lit("true"), "color": color(CARD), "transparency": lit("0D")}}],
         "border": [{"properties": {"show": lit("true" if border else "false"), "color": color(LINE), "radius": lit("8D")}}],
         "dropShadow": [{"properties": {"show": lit("false")}}],
         "padding": [{"properties": {"top": lit("6D"), "bottom": lit("4D"), "left": lit("8D"), "right": lit("8D")}}]}
    if title:
        o["title"] = [{"properties": {"show": lit("true"), "text": text(title), "fontSize": lit("12D"),
                                      "bold": lit("true"), "fontColor": color(NAVY)}}]
    else:
        o["title"] = [{"properties": {"show": lit("false")}}]
    o["subTitle"] = [{"properties": {"show": lit("false")}}]
    return o


class Page:
    def __init__(self, display, drill=None):
        self.name, self.display, self.visuals, self.drill = uid(), display, [], drill

    def add(self, vtype, x, y, w, h, query=None, objects=None, cobjects=None, extra=None, filters=None):
        v = {"visualType": vtype}
        if query:
            v["query"] = query
        if objects:
            v["objects"] = objects
        v["visualContainerObjects"] = cobjects if cobjects is not None else container()
        v["drillFilterOtherVisuals"] = True
        if extra:
            v.update(extra)
        item = {"$schema": SCHEMA + "visualContainer/2.15.0/schema.json", "name": uid(),
                "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "height": h, "width": w,
                             "tabOrder": len(self.visuals) * 1000}, "visual": v}
        if filters:
            item["filterConfig"] = {"filters": filters}
        self.visuals.append(item)
        return item

    # ---------------------------------------------------------------- building blocks
    def heading(self, title, subtitle):
        paragraphs = [{"textRuns": [{"value": title, "textStyle": {"fontWeight": "bold", "fontSize": "20pt", "color": NAVY}}]},
                      {"textRuns": [{"value": subtitle, "textStyle": {"fontSize": "10pt", "color": GREY}}]}]
        self.add("textbox", 16, 8, 640, 62, objects={"general": [{"properties": {"paragraphs": paragraphs}}]},
                 cobjects={"background": [{"properties": {"show": lit("false")}}],
                           "border": [{"properties": {"show": lit("false")}}]})

    def slicer(self, table, c, label, x, w=180, group=None):
        self.add("slicer", x, 14, w, 56,
                 query={"queryState": {"Values": {"projections": [col(table, c)]}}},
                 objects={"data": [{"properties": {"mode": text("Dropdown")}}],
                          "header": [{"properties": {"show": lit("true"), "text": text(label), "fontColor": color(NAVY)}}]},
                 cobjects=container(None),
                 extra={"syncGroup": {"groupName": group or (table + c), "fieldChanges": True, "filterChanges": True}})

    def nav_button(self, label, target, x, y, active):
        fill = NAVY if active else CARD
        fg = "#FFFFFF" if active else NAVY
        self.add("actionButton", x, y, 128, 30,
                 objects={"icon": [{"properties": {"show": lit("false")}, "selector": {"id": "default"}}],
                          "text": [{"properties": {"show": lit("true")}},
                                   {"properties": {"text": text(label), "fontColor": color(fg), "fontSize": lit("10D"),
                                                   "bold": lit("true")}, "selector": {"id": "default"}}],
                          "fill": [{"properties": {"show": lit("true")}},
                                   {"properties": {"fillColor": color(fill), "transparency": lit("0D")}, "selector": {"id": "default"}}],
                          "outline": [{"properties": {"show": lit("true")}},
                                      {"properties": {"lineColor": color(NAVY), "roundEdge": lit("6L")}, "selector": {"id": "default"}}]},
                 cobjects={"visualLink": [{"properties": {"show": lit("true"), "type": text("PageNavigation"),
                                                          "navigationSection": text(target)}}],
                           "title": [{"properties": {"show": lit("false")}}],
                           "background": [{"properties": {"show": lit("false")}}],
                           "border": [{"properties": {"show": lit("false")}}]})

    def card(self, measure, label, x, y, w=232, h=92, col_hex=NAVY):
        self.add("card", x, y, w, h,
                 query={"queryState": {"Values": {"projections": [meas(measure, label)]}}},
                 objects={"labels": [{"properties": {"color": color(col_hex), "fontSize": lit("24D"),
                                                     "labelDisplayUnits": lit("1D")}}],
                          "categoryLabels": [{"properties": {"show": lit("true"), "color": color(GREY), "fontSize": lit("10D")}}]},
                 cobjects=container(None))

    def chart(self, vtype, title, x, y, w, h, roles, sort=None, colors=None, labels=False, extra_objects=None, widths=None):
        for role in ("Category", "Series"):
            for pr in roles.get(role, []):
                pr["active"] = True
        query = {"queryState": {role: {"projections": projs} for role, projs in roles.items()}}
        if sort:
            field, direction = sort
            query["sortDefinition"] = {"sort": [{"field": field, "direction": direction}], "isDefaultSort": False}
        objects = {}
        if colors:
            objects["dataPoint"] = [{"properties": {"fill": color(colors)}}]
        if labels:
            objects["labels"] = [{"properties": {"show": lit("true"), "fontSize": lit("8D"), "labelDisplayUnits": lit("1D")}}]
        if vtype in ("clusteredBarChart", "clusteredColumnChart", "lineClusteredColumnComboChart", "lineChart"):
            objects["valueAxis"] = [{"properties": {"labelDisplayUnits": lit("1D")}}]
        if vtype in ("lineChart", "lineClusteredColumnComboChart"):
            objects["lineStyles"] = [{"properties": {"lineChartType": text("linear")}}]
        if extra_objects:
            objects.update(extra_objects)
        if widths:
            objects["columnWidth"] = [{"properties": {"value": lit("%dD" % px)}, "selector": {"metadata": ref}}
                                      for ref, px in widths.items()]
        return self.add(vtype, x, y, w, h, query=query, objects=objects or None, cobjects=container(title))


def nav(page, pages, y=74):
    labels = [("Overview", pages[0]), ("Deep dive", pages[1]), ("Tunisia vs peers", pages[2])]
    x = W - 16 - 3 * 134
    for label, target in labels:
        page.nav_button(label, target.name, x, y, target is page)
        x += 134


def slicers(page):
    page.slicer("Date", "Year", "Year", W - 16 - 2 * 186 - 6, group="Year")
    page.slicer("Recipient", "RecipientName", "Recipient", W - 16 - 186, w=186, group="Recipient")


# =====================================================================================
overview, deep, peers = Page("Overview"), Page("Deep dive"), Page("Tunisia vs peers")
donor = Page("Donor details", drill=("Donor", "DonorName"))
PAGE_LIST = [overview, deep, peers]
YEAR = col("Date", "Year")

# ---------------------------------------------------------------- 1. Overview (executive summary)
p = overview
p.heading("Following the Aid: aid to the MENA region", "Executive summary  |  OECD CRS 2019-2024  |  amounts in USD million")
slicers(p)
nav(p, PAGE_LIST)
cards = [("Total Disbursements", "Disbursed (USD M)", NAVY), ("Total Commitments", "Committed (USD M)", NAVY),
         ("Disbursement Rate", "Disbursement rate (target 85%)", TEAL), ("Grant Share", "Share given as grants", AMBER),
         ("Active Donors", "Active donors", BLUE)]
for i, (m, label, c) in enumerate(cards):
    p.card(m, label, 16 + i * 252, 112, w=240, col_hex=c)
p.chart("lineClusteredColumnComboChart", "Disbursed vs committed per year (USD M) and disbursement rate", 16, 216, 620, 240,
        {"Category": [YEAR], "Y": [meas("Total Disbursements", "Disbursed"), meas("Total Commitments", "Committed")],
         "Y2": [meas("Disbursement Rate", "Disbursement rate")]},
        sort=(col_field("Date", "Year"), "Ascending"))
p.chart("clusteredBarChart", "Who receives the most? (USD M)", 648, 216, 616, 240,
        {"Category": [col("Recipient", "RecipientName", "Recipient")], "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(meas_field("Total Disbursements"), "Descending"), colors=BLUE, labels=True)
p.chart("donutChart", "Grants or loans?", 16, 468, 380, 236,
        {"Category": [col("Flow Type", "FinancingInstrument", "Instrument")], "Y": [meas("Total Disbursements", "Disbursed")]},
        extra_objects={"labels": [{"properties": {"show": lit("true"), "labelStyle": text("Percent of total")}}]})
p.chart("lineChart", "Year-on-year change in disbursements", 408, 468, 420, 236,
        {"Category": [YEAR], "Y": [meas("YoY Growth %", "YoY growth")]},
        sort=(col_field("Date", "Year"), "Ascending"), colors=CORAL, labels=True)
p.chart("clusteredBarChart", "What kind of donor? (USD M)", 840, 468, 424, 236,
        {"Category": [col("Donor", "DonorType", "Donor type")], "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(meas_field("Total Disbursements"), "Descending"), colors=TEAL, labels=True)

# ---------------------------------------------------------------- 2. Deep dive
p = deep
p.heading("Deep dive: donors, instruments and sectors", "Right-click a donor in the table to drill through to its details")
slicers(p)
nav(p, PAGE_LIST)
p.chart("tableEx", "Donor ranking", 16, 112, 620, 290,
        {"Values": [col("Donor", "DonorName", "Donor"), meas("Total Disbursements", "Disbursed (USD M)"),
                    meas("Disbursement Rate", "Disb. rate"), meas("Grant Share", "Grant share"),
                    meas("Number of Activities", "Activities")]},
        sort=(meas_field("Total Disbursements"), "Descending"), widths={"Donor.DonorName": 215})
p.chart("hundredPercentStackedColumnChart", "Instrument mix per year", 648, 112, 616, 290,
        {"Category": [YEAR], "Series": [col("Flow Type", "FinancingInstrument", "Instrument")],
         "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(col_field("Date", "Year"), "Ascending"))
p.chart("clusteredBarChart", "Disbursements by sector (USD M)", 16, 414, 420, 290,
        {"Category": [col("Sector", "SectorPillar", "Sector pillar")], "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(meas_field("Total Disbursements"), "Descending"), colors=BLUE, labels=True)
p.chart("clusteredColumnChart", "When are new commitments signed? (USD M)", 448, 414, 400, 290,
        {"Category": [col("Date", "MonthShortName", "Month")], "Y": [meas("Commitments Signed", "Committed")]},
        sort=(col_field("Date", "MonthShortName"), "Ascending"), colors=AMBER)
p.chart("clusteredBarChart", "Who implements the aid? (USD M)", 860, 414, 404, 290,
        {"Category": [col("Channel", "ChannelCategoryName", "Channel")], "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(meas_field("Total Disbursements"), "Descending"), colors=TEAL, labels=True)

# ---------------------------------------------------------------- 3. Tunisia vs peers
p = peers
p.heading("Tunisia compared with its neighbours", "Each recipient's share of the money, how it is given and what it targets")
slicers(p)
nav(p, PAGE_LIST)
p.chart("tableEx", "Recipient comparison", 16, 112, 760, 290,
        {"Values": [col("Recipient", "RecipientName", "Recipient"),
                    meas("Total Disbursements", "Disbursed (USD M)"), meas("Share of MENA Aid", "Share of MENA"),
                    meas("Grant Share", "Grant share"), meas("Climate-related Share", "Climate share"),
                    meas("Gender Equality Share", "Gender share")]},
        sort=(meas_field("Total Disbursements"), "Descending"), widths={"Recipient.RecipientName": 170})
p.chart("lineChart", "Disbursements per sub-region (USD M)", 788, 112, 476, 290,
        {"Category": [YEAR], "Series": [col("Recipient", "SubRegion", "Sub-region")],
         "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(col_field("Date", "Year"), "Ascending"))
p.chart("clusteredBarChart", "Grant share by recipient", 16, 414, 620, 290,
        {"Category": [col("Recipient", "RecipientName", "Recipient")], "Y": [meas("Grant Share", "Grant share")]},
        sort=(meas_field("Grant Share"), "Descending"), colors=AMBER, labels=True)
p.chart("clusteredBarChart", "Climate-related share by recipient", 648, 414, 616, 290,
        {"Category": [col("Recipient", "RecipientName", "Recipient")], "Y": [meas("Climate-related Share", "Climate share")]},
        sort=(meas_field("Climate-related Share"), "Descending"), colors=TEAL, labels=True)

# ---------------------------------------------------------------- 4. Donor details (drill-through)
p = donor
p.heading("Donor details", "Drill-through page: right-click a donor on another page > Drill through > Donor details")
cards = [("Total Disbursements", "Disbursed (USD M)", NAVY), ("Disbursement Rate", "Disbursement rate", TEAL),
         ("Grant Share", "Share given as grants", AMBER), ("Number of Activities", "Activities", BLUE)]
for i, (m, label, c) in enumerate(cards):
    p.card(m, label, 16 + i * 316, 84, w=304, col_hex=c)
p.chart("clusteredBarChart", "Where does this donor's money go? (USD M)", 16, 188, 420, 516,
        {"Category": [col("Recipient", "RecipientName", "Recipient")], "Y": [meas("Total Disbursements", "Disbursed")]},
        sort=(meas_field("Total Disbursements"), "Descending"), colors=BLUE, labels=True)
p.chart("tableEx", "Largest activities", 448, 188, 816, 516,
        {"Values": [col("Aid Flows", "ProjectTitle", "Activity"), col("Recipient", "RecipientName", "Recipient"),
                    col("Date", "Year", "Year"), col("Flow Type", "FinancingInstrument", "Instrument"),
                    meas("Total Disbursements", "Disbursed (USD M)")]},
        sort=(meas_field("Total Disbursements"), "Descending"),
        widths={"Aid Flows.ProjectTitle": 330, "Recipient.RecipientName": 150})
p.card("Selected Donor", "Donor shown on this page", 700, 10, w=420, h=64, col_hex=BLUE)
p.add("actionButton", 1132, 22, 132, 40,
      objects={"icon": [{"properties": {"show": lit("true")}}],
               "text": [{"properties": {"show": lit("true")}},
                        {"properties": {"text": text("Back"), "fontColor": color(NAVY), "fontSize": lit("10D"), "bold": lit("true")},
                         "selector": {"id": "default"}}]},
      cobjects={"visualLink": [{"properties": {"show": lit("true"), "type": text("Back")}}],
                "title": [{"properties": {"show": lit("false")}}], "background": [{"properties": {"show": lit("false")}}],
                "border": [{"properties": {"show": lit("false")}}]})

# =====================================================================================
ALL = [overview, deep, peers, donor]
if os.path.exists(PAGES):
    shutil.rmtree(PAGES)
os.makedirs(PAGES)
for pg in ALL:
    folder = os.path.join(PAGES, pg.name)
    os.makedirs(os.path.join(folder, "visuals"))
    page = {"$schema": SCHEMA + "page/2.1.0/schema.json", "name": pg.name, "displayName": pg.display,
            "displayOption": "FitToPage", "height": H, "width": W,
            "objects": {"background": [{"properties": {"color": color(BG), "transparency": lit("0D")}}],
                        "outspace": [{"properties": {"color": color(BG)}}]}}
    if pg.drill:
        table, c = pg.drill
        fname, pname = uid(), uid()
        page["pageBinding"] = {"name": pname, "type": "Drillthrough", "referenceScope": "Default",
                               "parameters": [{"name": uid(), "boundFilter": fname, "fieldExpr": col_field(table, c)}]}
        page["filterConfig"] = {"filters": [{"name": fname, "field": col_field(table, c), "type": "Categorical",
                                             "howCreated": "Drillthrough"}]}
    json.dump(page, open(os.path.join(folder, "page.json"), "w", encoding="utf-8"), indent=2)
    for v in pg.visuals:
        vdir = os.path.join(folder, "visuals", v["name"])
        os.makedirs(vdir)
        json.dump(v, open(os.path.join(vdir, "visual.json"), "w", encoding="utf-8"), indent=2)

pages_meta = {"$schema": SCHEMA + "pagesMetadata/1.1.0/schema.json", "pageOrder": [pg.name for pg in ALL],
              "activePageName": overview.name}
json.dump(pages_meta, open(os.path.join(PAGES, "pages.json"), "w", encoding="utf-8"), indent=2)
print("report written:", len(ALL), "pages,", sum(len(pg.visuals) for pg in ALL), "visuals")
