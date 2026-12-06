"""Writes the semantic model (TMDL) of AidDashboard.pbip: tables from AidDW, relationships,
hierarchies and the DAX measures. Run with Power BI Desktop closed, then open the .pbip and Refresh.
Usage: python build_model.py"""
import csv
import os
import shutil
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEF = os.path.join(ROOT, "dashboard", "AidDashboard.SemanticModel", "definition")
META = os.path.join(ROOT, "report", "src", "_metadata.csv")
SERVER, DATABASE = "localhost", "AidDW"

# warehouse table -> model table name
TABLES = {"dw.FactAidFlow": "Aid Flows", "dw.DimDate": "Date", "dw.DimDonor": "Donor", "dw.DimRecipient": "Recipient",
          "dw.DimSector": "Sector", "dw.DimFlowType": "Flow Type", "dw.DimChannel": "Channel"}
TYPES = {"int": "int64", "bigint": "int64", "smallint": "int64", "tinyint": "int64", "bit": "boolean",
         "date": "dateTime", "datetime2": "dateTime"}

HIDDEN = {
    "Aid Flows": {"AidFlowKey", "ReportingDateKey", "CommitmentDateKey", "DonorKey", "RecipientKey", "SectorKey",
                  "FlowTypeKey", "ChannelKey", "ReportingYear", "CommitmentUSDm", "DisbursementUSDm", "ReceivedUSDm",
                  "CommitmentConstUSDm", "DisbursementConstUSDm", "GrantEquivalentUSDm", "IsCommitmentBlank",
                  "IsDisbursementBlank", "GenderMarker", "EnvironmentMarker", "ClimateMitigationMarker",
                  "ClimateAdaptationMarker", "BiodiversityMarker", "DesertificationMarker", "NutritionMarker",
                  "DisabilityMarker", "SourceCleanRowID", "ETLLoadDateTime"},
    "Date": {"DateKey", "QuarterNumber", "MonthNumber", "YearMonth", "DayOfWeekNumber"},
    "Donor": {"DonorKey", "DonorCode", "AgencyCode", "DonorISOCode"},
    "Recipient": {"RecipientKey", "RecipientCode", "RegionCode"},
    "Sector": {"SectorKey", "PurposeCode", "SectorCode", "SectorGroupCode"},
    "Flow Type": {"FlowTypeKey", "CategoryCode", "FlowCode", "FinanceTypeCode"},
    "Channel": {"ChannelKey", "ChannelCode", "ParentChannelCode"},
}
SORT_BY = {("Date", "MonthName"): "MonthNumber", ("Date", "MonthShortName"): "MonthNumber",
           ("Date", "QuarterName"): "QuarterNumber", ("Date", "DayName"): "DayOfWeekNumber",
           ("Date", "YearMonthName"): "YearMonth"}
CATEGORY = {("Recipient", "MapCountryName"): "Country"}
HIERARCHIES = {
    "Date": ("Calendar", [("Year", "Year"), ("Quarter", "QuarterName"), ("Month", "MonthName")]),
    "Donor": ("Donor Hierarchy", [("Donor Group", "DonorGroup"), ("Donor Type", "DonorType"), ("Donor", "DonorName"), ("Agency", "AgencyName")]),
    "Recipient": ("Recipient Hierarchy", [("Region", "RegionName"), ("Sub-region", "SubRegion"), ("Recipient", "RecipientName")]),
    "Sector": ("Sector Hierarchy", [("Pillar", "SectorPillar"), ("Sector", "SectorName"), ("Purpose", "PurposeName")]),
    "Flow Type": ("Flow Hierarchy", [("Category", "CategoryName"), ("Flow", "FlowName"), ("Finance Type", "FinanceTypeName"), ("Aid Type", "AidTypeName")]),
    "Channel": ("Channel Hierarchy", [("Channel Category", "ChannelCategoryName"), ("Channel", "ChannelName")]),
}

# ------------------------------------------------------------------ measures: (name, folder, format, DAX lines)
M = "'Aid Flows'"
MEASURES = [
    ("Total Disbursements", "1 Amounts", "#,0.0", ["SUM('Aid Flows'[DisbursementUSDm])"]),
    ("Total Commitments", "1 Amounts", "#,0.0", ["SUM('Aid Flows'[CommitmentUSDm])"]),
    ("Disbursements (constant prices)", "1 Amounts", "#,0.0", ["SUM('Aid Flows'[DisbursementConstUSDm])"]),
    ("Grant Equivalent", "1 Amounts", "#,0.0", ["SUM('Aid Flows'[GrantEquivalentUSDm])"]),
    ("Number of Activities", "2 Counts", "#,0", ["COUNTROWS('Aid Flows')"]),
    ("Active Donors", "2 Counts", "#,0", [
        "COUNTROWS (",
        "    SUMMARIZE ( FILTER ( 'Aid Flows', 'Aid Flows'[DisbursementUSDm] > 0 ), Donor[DonorCode] )",
        ")"]),
    ("Disbursement Rate", "3 KPIs", "0.0%", ["DIVIDE ( [Total Disbursements], [Total Commitments] )"]),
    ("Disbursement Rate Target", "3 KPIs", "0%", ["0.85"]),
    ("Target Achievement", "3 KPIs", "0%", ["DIVIDE ( [Disbursement Rate], [Disbursement Rate Target] )"]),
    ("Grant Share", "3 KPIs", "0.0%", [
        "DIVIDE (",
        "    CALCULATE ( [Total Disbursements], 'Flow Type'[FinancingInstrument] = \"Grant\" ),",
        "    [Total Disbursements]",
        ")"]),
    ("Loan Share", "3 KPIs", "0.0%", [
        "DIVIDE (",
        "    CALCULATE ( [Total Disbursements], 'Flow Type'[FinancingInstrument] IN { \"Debt instrument\", \"Mezzanine finance\" } ),",
        "    [Total Disbursements]",
        ")"]),
    ("Climate-related Share", "3 KPIs", "0.0%", [
        "DIVIDE (",
        "    CALCULATE (",
        "        [Total Disbursements],",
        "        FILTER ( 'Aid Flows', 'Aid Flows'[ClimateMitigationMarker] IN { 1, 2 } || 'Aid Flows'[ClimateAdaptationMarker] IN { 1, 2 } )",
        "    ),",
        "    [Total Disbursements]",
        ")"]),
    ("Gender Equality Share", "3 KPIs", "0.0%", [
        "-- share of the money that was screened for gender",
        "DIVIDE (",
        "    CALCULATE ( [Total Disbursements], 'Aid Flows'[GenderMarker] IN { 1, 2 } ),",
        "    CALCULATE ( [Total Disbursements], NOT ISBLANK ( 'Aid Flows'[GenderMarker] ) )",
        ")"]),
    ("Top 5 Donor Share", "3 KPIs", "0.0%", [
        "VAR TopDonors = TOPN ( 5, VALUES ( Donor[DonorName] ), [Total Disbursements] )",
        "RETURN",
        "    DIVIDE ( CALCULATE ( [Total Disbursements], TopDonors ), [Total Disbursements] )"]),
    ("Average Activity Size", "3 KPIs", "#,0.00", ["DIVIDE ( [Total Disbursements], [Number of Activities] )"]),
    ("Share of MENA Aid", "3 KPIs", "0.0%", [
        "DIVIDE ( [Total Disbursements], CALCULATE ( [Total Disbursements], REMOVEFILTERS ( Recipient ) ) )"]),
    ("Disbursements Last Year", "4 Time intelligence", "#,0.0", [
        "CALCULATE ( [Total Disbursements], SAMEPERIODLASTYEAR ( 'Date'[FullDate] ) )"]),
    ("YoY Growth %", "4 Time intelligence", "0.0%", [
        "VAR LastYear = [Disbursements Last Year]",
        "RETURN",
        "    IF ( NOT ISBLANK ( LastYear ), DIVIDE ( [Total Disbursements] - LastYear, LastYear ) )"]),
    ("Commitments Signed", "4 Time intelligence", "#,0.0", [
        "-- uses the commitment date instead of the reporting year (inactive relationship)",
        "CALCULATE (",
        "    [Total Commitments],",
        "    USERELATIONSHIP ( 'Aid Flows'[CommitmentDateKey], 'Date'[DateKey] ),",
        "    KEEPFILTERS ( 'Date'[Year] >= 2019 )  -- drops commitments dated outside 2019-2024",
        ")"]),
    ("Selected Donor", "5 Labels", None, ["SELECTEDVALUE ( Donor[DonorName], \"All donors\" )"]),
    ("Selection Label", "5 Labels", None, [
        "\"Showing: \" & SELECTEDVALUE ( Recipient[RecipientName], \"all MENA recipients\" )",
        "    & \" | \" & IF ( ISFILTERED ( 'Date'[Year] ), \"selected years\", \"2019-2024\" )"]),
]


def q(name):
    """quote a TMDL object name if needed"""
    needs = any(ch in name for ch in " -%()&.") or name in ("Date",)
    return "'" + name.replace("'", "''") + "'" if needs else name


def tag():
    return str(uuid.uuid4())


meta = {}
for r in csv.DictReader(open(META, encoding="utf-8-sig")):
    meta.setdefault(r["table"], []).append(r)


def table_tmdl(src, name):
    schema, item = src.split(".")
    out = ["table " + q(name), "\tlineageTag: " + tag()]
    if name == "Date":
        out.append("\tdataCategory: Time")
    out.append("")
    for c in meta[src]:
        col = c["column"]
        base = c["type"].split("(")[0]
        dtype = TYPES.get(base, "double" if base == "decimal" else "string")
        lines = ["\tcolumn " + q(col), "\t\tdataType: " + dtype]
        if col in HIDDEN.get(name, ()):
            lines.append("\t\tisHidden")
        if name == "Date" and col == "FullDate":
            lines.append("\t\tisKey")
            lines.append("\t\tformatString: dd/mm/yyyy")
        elif dtype == "double":
            lines.append("\t\tformatString: #,0.0")
        elif dtype == "int64":
            lines.append("\t\tformatString: 0")
        elif dtype == "dateTime":
            lines.append("\t\tformatString: General Date")
        lines.append("\t\tlineageTag: " + tag())
        lines.append("\t\tsummarizeBy: none")
        lines.append("\t\tsourceColumn: " + col)
        if (name, col) in SORT_BY:
            lines.append("\t\tsortByColumn: " + SORT_BY[(name, col)])
        if (name, col) in CATEGORY:
            lines.append("\t\tdataCategory: " + CATEGORY[(name, col)])
        lines += ["", "\t\tannotation SummarizationSetBy = User", ""]
        out += lines
    if name in HIERARCHIES:
        hname, levels = HIERARCHIES[name]
        out += ["\thierarchy " + q(hname), "\t\tlineageTag: " + tag(), ""]
        for lvl, col in levels:
            out += ["\t\tlevel " + q(lvl), "\t\t\tlineageTag: " + tag(), "\t\t\tcolumn: " + col, ""]
    var = schema + "_" + item
    steps = ["\t\t\t\tlet",
             "\t\t\t\t    Source = Sql.Database(\"%s\", \"%s\")," % (SERVER, DATABASE),
             "\t\t\t\t    %s = Source{[Schema=\"%s\",Item=\"%s\"]}[Data]%s" % (var, schema, item, "," if name == "Date" else "")]
    if name == "Date":
        # only the years of the study: the date table must have no gaps and no blank date (the -1 row)
        steps += ["\t\t\t\t    #\"Kept 2019-2024\" = Table.SelectRows(%s, each [Year] >= 2019 and [Year] <= 2024)" % var,
                  "\t\t\t\tin", "\t\t\t\t    #\"Kept 2019-2024\""]
    else:
        steps += ["\t\t\t\tin", "\t\t\t\t    " + var]
    out += ["\tpartition " + q(name) + " = m", "\t\tmode: import", "\t\tsource ="] + steps + ["",
            "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def measures_tmdl():
    out = ["table 'Key Measures'", "\tlineageTag: " + tag(), ""]
    for name, folder, fmt, dax in MEASURES:
        if len(dax) == 1:
            out.append("\tmeasure " + q(name) + " = " + dax[0])
        else:
            out.append("\tmeasure " + q(name) + " =")
            out += ["\t\t\t" + l for l in dax]
        if fmt:
            out.append("\t\tformatString: " + fmt)
        out += ["\t\tdisplayFolder: " + folder, "\t\tlineageTag: " + tag(), ""]
    out += ["\tcolumn Column", "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0", "\t\tlineageTag: " + tag(),
            "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Column]", "",
            "\t\tannotation SummarizationSetBy = User", "",
            "\tpartition 'Key Measures' = calculated", "\t\tmode: import", "\t\tsource = ROW ( \"Column\", 0 )", "",
            "\tannotation PBI_Id = " + uuid.uuid4().hex, ""]
    return "\n".join(out)


RELATIONSHIPS = [
    ("Aid Flows", "ReportingDateKey", "Date", "DateKey", True),
    ("Aid Flows", "CommitmentDateKey", "Date", "DateKey", False),
    ("Aid Flows", "DonorKey", "Donor", "DonorKey", True),
    ("Aid Flows", "RecipientKey", "Recipient", "RecipientKey", True),
    ("Aid Flows", "SectorKey", "Sector", "SectorKey", True),
    ("Aid Flows", "FlowTypeKey", "Flow Type", "FlowTypeKey", True),
    ("Aid Flows", "ChannelKey", "Channel", "ChannelKey", True),
]

# ------------------------------------------------------------------ write
tables_dir = os.path.join(DEF, "tables")
for f in os.listdir(tables_dir):
    os.remove(os.path.join(tables_dir, f))
for src, name in TABLES.items():
    open(os.path.join(tables_dir, name + ".tmdl"), "w", encoding="utf-8", newline="\n").write(table_tmdl(src, name))
open(os.path.join(tables_dir, "Key Measures.tmdl"), "w", encoding="utf-8", newline="\n").write(measures_tmdl())

rel = []
for ft, fc, tt, tc, active in RELATIONSHIPS:
    rel += ["relationship " + tag()]
    if not active:
        rel.append("\tisActive: false")
    rel += ["\tfromColumn: " + q(ft) + "." + fc, "\ttoColumn: " + q(tt) + "." + tc, ""]
open(os.path.join(DEF, "relationships.tmdl"), "w", encoding="utf-8", newline="\n").write("\n".join(rel))

order = list(TABLES.values()) + ["Key Measures"]
model = ["model Model", "\tculture: en-GB", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US",
         "\tvalueFilterBehavior: independent", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
         "annotation __PBI_TimeIntelligenceEnabled = 0", "",
         "annotation PBI_QueryOrder = [" + ",".join('"%s"' % t for t in TABLES.values()) + "]", "",
         "annotation PBI_ProTooling = [\"DevMode\"]", ""]
model += ["ref table " + q(t) for t in order] + ["", "ref cultureInfo en-GB", ""]
open(os.path.join(DEF, "model.tmdl"), "w", encoding="utf-8", newline="\n").write("\n".join(model))

# the diagram layout and the cached data refer to the old table names: Power BI rebuilds them
layout = os.path.join(DEF, "..", "diagramLayout.json")
if os.path.exists(layout):
    os.remove(layout)
cache = os.path.join(DEF, "..", ".pbi", "cache.abf")
if os.path.exists(cache):
    os.remove(cache)
print("model written:", len(TABLES) + 1, "tables,", len(RELATIONSHIPS), "relationships,", len(MEASURES), "measures")
