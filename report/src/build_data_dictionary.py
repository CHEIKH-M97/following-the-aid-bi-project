"""Builds dw_design/Data_Dictionary.xlsx from the real AidDW metadata (_metadata.csv, exported from
INFORMATION_SCHEMA) plus our own column descriptions. Source-column descriptions come from the OECD codebook."""
import csv
import os
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "dw_design", "Data_Dictionary.xlsx")
CODEBOOK = os.path.join(ROOT, "data_raw", "DAC-CRS-CODES.xlsx")

meta = {}
for r in csv.DictReader(open(os.path.join(HERE, "_metadata.csv"), encoding="utf-8-sig")):
    meta.setdefault(r["table"], []).append(r)

# ------------------------------------------------------------------ OECD descriptions of the source columns
oecd = {}
wb = openpyxl.load_workbook(CODEBOOK, read_only=True, data_only=True)
for row in wb["CRS bulk data - codebook"].iter_rows(min_row=4, values_only=True):
    if row[1]:
        text = (row[4] or "").strip().replace("\n", " ")
        first = text.split(". ")[0].rstrip(".") + "." if text else ""
        oecd[str(row[1]).strip().lower()] = (row[2] or "", first[:300])

CRS = "CRS files"
# ------------------------------------------------------------------ table overview
TABLES = [
    # table, role, grain / content, loaded by
    ("dw.FactAidFlow", "Fact", "One CRS activity record for one reporting year, recipient in the MENA region (after cleaning and de-duplication).", "09_Load_FactAidFlow"),
    ("dw.DimDate", "Dimension", "One row per calendar day, 1970-2035. Used twice by the fact (reporting date and commitment date).", "script 05 (generated in SQL)"),
    ("dw.DimDonor", "Dimension", "One row per donor + agency (e.g. France / AFD).", "04_Load_DimDonor"),
    ("dw.DimRecipient", "Dimension", "One row per recipient country or regional bucket of the MENA scope.", "05_Load_DimRecipient"),
    ("dw.DimSector", "Dimension", "One row per CRS purpose code.", "06_Load_DimSector"),
    ("dw.DimFlowType", "Dimension", "One row per combination of flow category, flow, finance type and aid type.", "07_Load_DimFlowType"),
    ("dw.DimChannel", "Dimension", "One row per channel of delivery (first implementing partner).", "08_Load_DimChannel"),
    ("stg.CRS_Raw", "Staging (landing)", "One row per line of the six CRS files, all regions, kept as text.", "01_Load_Staging"),
    ("stg.CRS_Clean", "Staging (clean)", "MENA rows only, trimmed, typed, defaults applied, exact duplicates removed.", "03_Clean_Staging"),
    ("stg.CRS_Reject", "Staging (errors)", "Lines or rows that could not be read or converted.", "01 and 03"),
    ("stg.Lkp_AidType", "Lookup", "Aid type (co-operation modality) labels.", "02_Load_Lookups"),
    ("stg.Lkp_FinanceType", "Lookup", "Type of finance labels.", "02_Load_Lookups"),
    ("stg.Lkp_Category", "Lookup", "Flow category labels (ODA, OOF ...).", "02_Load_Lookups"),
    ("stg.Lkp_BiMulti", "Lookup", "Collaboration type labels (bilateral / multilateral ...).", "02_Load_Lookups"),
    ("stg.Lkp_DonorGroup", "Lookup", "Official OECD donor lists: DAC members, multilaterals, non-DAC countries, private donors.", "02_Load_Lookups"),
    ("stg.Lkp_ChannelCategory", "Lookup", "Channel categories (public sector, NGOs, multilaterals ...).", "02_Load_Lookups"),
    ("etl.Run", "ETL audit", "One row per execution of 00_Master.", "00_Master"),
    ("etl.LoadLog", "ETL audit", "Row counts of every data flow (read / inserted / rejected / filtered out).", "all packages"),
]

# ------------------------------------------------------------------ column descriptions: (description, source, transformation)
K = "Surrogate key (IDENTITY)."
D = {
 "dw.FactAidFlow": {
  "AidFlowKey": ("Surrogate key of the fact row.", "-", "IDENTITY"),
  "ReportingDateKey": ("FK to DimDate: January 1st of the reporting year. Active relationship in Power BI.", "Year", "Year * 10000 + 101"),
  "CommitmentDateKey": ("FK to DimDate: date of the latest commitment. -1 when the date is missing.", "CommitmentDate", "yyyymmdd; Lookup on DimDate; not found -> -1"),
  "DonorKey": ("FK to DimDonor.", "DonorCode + AgencyCode", "Lookup on DimDonor; not found -> -1"),
  "RecipientKey": ("FK to DimRecipient.", "RecipientCode", "Lookup on DimRecipient; not found -> -1"),
  "SectorKey": ("FK to DimSector.", "PurposeCode", "Lookup on DimSector; not found -> -1"),
  "FlowTypeKey": ("FK to DimFlowType.", "Category, FlowCode, Finance_T, Aid_T", "Lookup on DimFlowType; not found -> -1"),
  "ChannelKey": ("FK to DimChannel.", "ChannelCode", "Lookup on DimChannel; not found -> -1"),
  "ReportingYear": ("Year the flows were reported for (degenerate dimension).", "Year", "converted to SMALLINT"),
  "CrsID": ("OECD activity identifier. Not unique: one activity can have several lines.", "CrsID", "trimmed, blank -> NULL"),
  "ProjectNumber": ("Donor's own project number.", "ProjectNumber", "trimmed, blank -> NULL"),
  "ProjectTitle": ("Title of the activity, used in drill-through pages.", "ProjectTitle", "HTML entities repaired; blank, '-' or #NAME? -> ShortDescription -> 'Not provided'"),
  "CommitmentUSDm": ("Amount committed, current USD millions.", "USD_Commitment", "blank -> 0 (flag IsCommitmentBlank)"),
  "DisbursementUSDm": ("Amount disbursed during the year, current USD millions.", "USD_Disbursement", "blank -> 0 (flag IsDisbursementBlank)"),
  "ReceivedUSDm": ("Amount received back (loan repayments, reflows), current USD millions.", "USD_Received", "blank -> 0"),
  "CommitmentConstUSDm": ("Commitment at constant prices (deflated), USD millions.", "USD_Commitment_Defl", "blank -> 0"),
  "DisbursementConstUSDm": ("Disbursement at constant prices (deflated), USD millions.", "USD_Disbursement_Defl", "blank -> 0"),
  "GrantEquivalentUSDm": ("Grant equivalent of the flow (how concessional it is), USD millions.", "USD_GrantEquiv", "blank -> 0"),
  "IsCommitmentBlank": ("1 when the source had no commitment amount.", "USD_Commitment", "derived"),
  "IsDisbursementBlank": ("1 when the source had no disbursement amount.", "USD_Disbursement", "derived"),
  "GenderMarker": ("Gender equality marker: 0 not targeted, 1 significant, 2 principal, NULL not screened.", "Gender", "blank -> NULL, TINYINT"),
  "EnvironmentMarker": ("Environment marker (same 0/1/2/NULL scale).", "Environment", "blank -> NULL"),
  "ClimateMitigationMarker": ("Rio marker climate change mitigation (0/1/2/NULL).", "ClimateMitigation", "blank -> NULL"),
  "ClimateAdaptationMarker": ("Rio marker climate change adaptation (0/1/2/NULL).", "ClimateAdaptation", "blank -> NULL"),
  "BiodiversityMarker": ("Rio marker biodiversity (0/1/2/NULL).", "Biodiversity", "blank -> NULL"),
  "DesertificationMarker": ("Rio marker desertification (0/1/2/NULL).", "Desertification", "blank -> NULL"),
  "NutritionMarker": ("Nutrition marker (0/1/2/NULL).", "Nutrition", "blank -> NULL"),
  "DisabilityMarker": ("Disability inclusion marker (0/1/2/NULL).", "Disability", "blank -> NULL"),
  "SourceCleanRowID": ("Row of stg.CRS_Clean the fact comes from (lineage).", "-", "copied"),
  "ETLLoadDateTime": ("When the row was loaded.", "-", "default SYSDATETIME()"),
 },
 "dw.DimDate": {
  "DateKey": ("Date key in yyyymmdd format; -1 = unknown date.", "-", "generated"),
  "FullDate": ("Calendar date.", "-", "generated 1970-01-01 .. 2035-12-31"),
  "Year": ("Year (hierarchy level 1).", "-", "YEAR()"),
  "QuarterNumber": ("Quarter number 1-4.", "-", "DATEPART(QUARTER)"),
  "QuarterName": ("Quarter label Q1-Q4 (hierarchy level 2).", "-", "derived"),
  "YearQuarter": ("Year and quarter, e.g. 2024-Q1.", "-", "derived"),
  "MonthNumber": ("Month number 1-12, sort key for MonthName.", "-", "MONTH()"),
  "MonthName": ("Month name (hierarchy level 3).", "-", "DATENAME (English)"),
  "MonthShortName": ("Jan, Feb ...", "-", "derived"),
  "YearMonth": ("yyyymm, sort key.", "-", "derived"),
  "YearMonthName": ("Year and month, e.g. 2024-03.", "-", "derived"),
  "DayOfMonth": ("Day of month (hierarchy level 4).", "-", "DAY()"),
  "DayOfWeekNumber": ("1 = Monday ... 7 = Sunday.", "-", "DATEPART(WEEKDAY), DATEFIRST 1"),
  "DayName": ("Weekday name.", "-", "DATENAME"),
  "IsWeekend": ("1 for Saturday and Sunday.", "-", "derived"),
  "PeriodPhase": ("Our business period: Pre-COVID (<2020), COVID (2020-2021), Recovery (2022+).", "-", "derived"),
 },
 "dw.DimDonor": {
  "DonorKey": (K, "-", "IDENTITY"),
  "DonorCode": ("OECD donor code (business key, with AgencyCode).", "DonorCode", "INT"),
  "AgencyCode": ("Agency code inside the donor (business key, with DonorCode).", "AgencyCode", "blank -> 0"),
  "DonorISOCode": ("Donor code used by the OECD Data Explorer (ISO-3 for countries).", "DEDonorcode", "trimmed"),
  "DonorName": ("Donor name, e.g. Germany, EU Institutions, Islamic Development Bank.", "DonorName", "name of the most recent year"),
  "AgencyName": ("Extending agency, e.g. AFD, GIZ, KfW.", "AgencyName", "trimmed, blank -> 'Unspecified agency'"),
  "DonorGroup": ("Official OECD donor group: DAC member, Multilateral organisation, Non-DAC country, Private donor.", "DAC-CRS-CODES.xlsx, sheet Donor", "Lookup on stg.Lkp_DonorGroup"),
  "DonorType": ("Finer donor family: Bilateral (country), United Nations, World Bank Group, EU institutions, IMF, Regional development banks, Arab & OPEC funds, Private foundations & lotteries, Other multilateral funds.", "DEDonorcode", "rule on the code prefix (Derived Column)"),
 },
 "dw.DimRecipient": {
  "RecipientKey": (K, "-", "IDENTITY"),
  "RecipientCode": ("OECD recipient code (business key).", "RecipientCode", "INT"),
  "RecipientISOCode": ("ISO-3 code for countries (TUN, MAR ...), OECD code for regional buckets.", "DERecipientcode", "trimmed"),
  "RecipientName": ("Recipient name as published by the OECD.", "RecipientName", "trimmed"),
  "MapCountryName": ("Name a map visual recognises (Palestine, Syria). NULL for regional buckets.", "RecipientName", "Derived Column"),
  "RegionCode": ("OECD region code.", "RegionCode", "INT"),
  "RegionName": ("Middle East or North of Sahara (hierarchy level 1).", "RegionName", "trimmed"),
  "SubRegion": ("Our grouping: Maghreb, Mashreq, Other Middle East, Regional / unspecified.", "DERecipientcode", "Derived Column"),
  "IncomeGroupName": ("World Bank / DAC income group (LDCs, LMICs, UMICs ...).", "IncomegroupName", "blank -> 'Unspecified'"),
  "IsRegionalBucket": ("1 for 'Middle East, regional' and 'North of Sahara, regional'.", "RecipientName", "Derived Column"),
  "IsTunisia": ("1 for Tunisia, our focus country.", "DERecipientcode", "= 'TUN'"),
 },
 "dw.DimSector": {
  "SectorKey": (K, "-", "IDENTITY"),
  "PurposeCode": ("CRS purpose code, 5 digits (business key).", "PurposeCode", "INT"),
  "PurposeName": ("Purpose, e.g. Higher education, Emergency food assistance (hierarchy level 3).", "PurposeName", "name of the most recent year"),
  "SectorCode": ("3-digit sector code.", "SectorCode", "blank -> first 3 digits of PurposeCode"),
  "SectorName": ("Sector name without the numbering prefix (hierarchy level 2).", "SectorName", "prefix such as 'I.5.a.' removed"),
  "SectorGroupCode": ("Numbering prefix taken from the source name, e.g. I.5.a.", "SectorName", "first token when it contains a dot"),
  "SectorPillar": ("Top level of the DAC sector classification, e.g. I. Social Infrastructure & Services (hierarchy level 1).", "SectorName / SectorCode", "Roman numeral of the prefix; 910/930/998 mapped by code"),
 },
 "dw.DimFlowType": {
  "FlowTypeKey": (K, "-", "IDENTITY"),
  "CategoryCode": ("Flow category code (10 ODA, 21 OOF, 30 private development finance, 60 PSI).", "Category", "SMALLINT"),
  "CategoryName": ("Flow category label (hierarchy level 1).", "DAC-CRS-CODES.xlsx, sheet Type of flow", "Lookup on stg.Lkp_Category"),
  "FlowCode": ("Flow code.", "FlowCode", "SMALLINT"),
  "FlowName": ("ODA Grants, ODA Loans, Other Official Flows ... (hierarchy level 2).", "FlowName", "trimmed"),
  "FinanceTypeCode": ("Type of finance code (110 standard grant, 421 standard loan ...).", "Finance_T", "SMALLINT"),
  "FinanceTypeName": ("Type of finance label (hierarchy level 3).", "DAC-CRS-CODES.xlsx, sheet Type of finance", "Lookup on stg.Lkp_FinanceType"),
  "AidTypeCode": ("Aid type / co-operation modality code (C01 project, D02 technical assistance ...).", "Aid_T", "blank -> 'UNK'"),
  "AidTypeName": ("Aid type label (hierarchy level 4).", "DAC-CRS-CODES.xlsx, sheet Co-operation modalities", "Lookup on stg.Lkp_AidType"),
  "FinancingInstrument": ("Grant, Debt instrument, Mezzanine finance, Equity, Debt relief, Guarantee.", "Finance_T", "code ranges of the OECD finance-type headings"),
 },
 "dw.DimChannel": {
  "ChannelKey": (K, "-", "IDENTITY"),
  "ChannelCode": ("Channel of delivery code (business key). 0 = not reported.", "ChannelCode", "blank -> 0"),
  "ChannelName": ("First implementing partner, e.g. Recipient Government, UNICEF, International NGO.", "ChannelName", "blank -> 'Unspecified channel'"),
  "ParentChannelCode": ("Parent in the OECD channel hierarchy.", "ParentChannelCode", "blank -> NULL"),
  "ChannelCategoryName": ("Public sector, NGOs and civil society, PPPs, Multilateral organisations, Universities, Private sector, Other (hierarchy level 1).", "DAC-CRS-CODES.xlsx, sheet Channel code", "first digit of the code; Lookup on stg.Lkp_ChannelCategory"),
 },
}

CLEAN_SRC = {  # stg.CRS_Clean column -> (source column, rule)
 "SourceFile": ("file name", "set by the Foreach loop"), "ReportingYear": ("Year", "SMALLINT"),
 "DonorCode": ("DonorCode", "INT"), "DonorISOCode": ("DEDonorcode", "blank -> NULL"), "DonorName": ("DonorName", "trim"),
 "DonorType": ("DEDonorcode", "prefix rule"), "AgencyCode": ("AgencyCode", "blank -> 0"), "AgencyName": ("AgencyName", "blank -> 'Unspecified agency'"),
 "RecipientCode": ("RecipientCode", "INT"), "RecipientISOCode": ("DERecipientcode", "blank -> NULL"), "RecipientName": ("RecipientName", "trim"),
 "RegionCode": ("RegionCode", "blank -> NULL"), "RegionName": ("RegionName", "only Middle East / North of Sahara kept"),
 "IncomeGroupName": ("IncomegroupName", "blank -> 'Unspecified'"), "CategoryCode": ("Category", "SMALLINT"), "FlowCode": ("FlowCode", "SMALLINT"),
 "FlowName": ("FlowName", "trim"), "FinanceTypeCode": ("Finance_T", "SMALLINT"), "AidTypeCode": ("Aid_T", "blank -> 'UNK'"),
 "BiMultiCode": ("Bi_Multi", "value 2 excluded (double counting)"), "PurposeCode": ("PurposeCode", "INT"), "PurposeName": ("PurposeName", "trim"),
 "SectorCode": ("SectorCode", "blank -> PurposeCode / 100"), "SectorName": ("SectorName", "numbering prefix removed"), "SectorGroupCode": ("SectorName", "numbering prefix"),
 "ChannelCode": ("ChannelCode", "blank -> 0"), "ChannelName": ("ChannelName", "blank -> 'Unspecified channel'"), "ParentChannelCode": ("ParentChannelCode", "blank -> NULL"),
 "CrsID": ("CrsID", "trim, blank -> NULL"), "ProjectNumber": ("ProjectNumber", "trim, blank -> NULL"),
 "ProjectTitle": ("ProjectTitle", "HTML entities repaired; blank, '-' or #NAME? -> ShortDescription -> 'Not provided'"),
 "CommitmentDate": ("CommitmentDate", "DATE, blank -> NULL"), "ExpectedStartDate": ("ExpectedStartDate", "DATE, blank -> NULL"),
 "CompletionDate": ("CompletionDate", "DATE, blank -> NULL"),
 "IsCommitmentBlank": ("USD_Commitment", "1 if blank"), "IsDisbursementBlank": ("USD_Disbursement", "1 if blank"),
}
for c in ["USD_Commitment", "USD_Disbursement", "USD_Received", "USD_Commitment_Defl", "USD_Disbursement_Defl", "USD_GrantEquiv"]:
    CLEAN_SRC[c] = (c, "DECIMAL(19,6), blank -> 0")
for c, s in [("GenderMarker", "Gender"), ("EnvironmentMarker", "Environment"), ("ClimateMitigationMarker", "ClimateMitigation"),
             ("ClimateAdaptationMarker", "ClimateAdaptation"), ("BiodiversityMarker", "Biodiversity"),
             ("DesertificationMarker", "Desertification"), ("NutritionMarker", "Nutrition"), ("DisabilityMarker", "Disability")]:
    CLEAN_SRC[c] = (s, "TINYINT, blank -> NULL (not screened)")

OTHER = {
 "stg.CRS_Reject": {"RejectID": "Identity.", "SourceFile": "File (or source row) the rejected line came from.",
                    "ErrorCode": "SSIS error code.", "ErrorColumn": "SSIS lineage id of the column that failed.",
                    "RawLine": "The line as read, or a summary of the row that failed conversion.",
                    "RejectStage": "'Flat file parse' (package 01) or 'Type conversion' (package 03).", "LoadDateTime": "When it was rejected."},
 "etl.Run": {"RunID": "Run number.", "StartedAt": "Start of 00_Master.", "FinishedAt": "End of 00_Master.", "Status": "Running / Succeeded."},
 "etl.LoadLog": {"LoadLogID": "Identity.", "RunID": "FK to etl.Run.", "PackageName": "SSIS package.", "StepName": "Data flow or step.",
                 "TargetTable": "Table loaded.", "RowsRead": "Rows read by the step.", "RowsInserted": "Rows written.",
                 "RowsRejected": "Rows sent to an error output.", "RowsFilteredOut": "Rows excluded on purpose (out of scope, duplicates, already loaded, heading rows).",
                 "LoggedAt": "When the row counts were logged."},
}

# ------------------------------------------------------------------ workbook
NAVY, LIGHT, GRID = "1F3A5F", "EAF0F8", "B8C4D6"
head_font = Font(name="Calibri", bold=True, color="FFFFFF", size=10)
body_font = Font(name="Calibri", size=10)
head_fill = PatternFill("solid", fgColor=NAVY)
zebra = PatternFill("solid", fgColor=LIGHT)
thin = Side(style="thin", color=GRID)
border = Border(left=thin, right=thin, top=thin, bottom=thin)


def sheet(wb, title, header, rows, widths, group_col=None):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill, c.border = head_font, head_fill, border
        c.alignment = Alignment(vertical="center", wrap_text=True)
    prev, band = None, False
    for r in rows:
        ws.append(r)
        if group_col is not None and r[group_col] != prev:
            band, prev = not band, r[group_col]
        for c in ws[ws.max_row]:
            c.font, c.border = body_font, border
            c.alignment = Alignment(vertical="top", wrap_text=True)
            if group_col is not None and band:
                c.fill = zebra
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


wb = openpyxl.Workbook()
wb.remove(wb.active)

# Sheet 1: tables
rows = []
for t, role, grain, pkg in TABLES:
    cols = meta.get(t, [])
    n = cols[0]["rows"] if cols else ""
    rows.append([t, role, grain, len(cols), int(n) if n else 0, pkg])
ws = sheet(wb, "Tables", ["Table", "Role", "Grain / content", "Columns", "Rows (last load)", "Loaded by"], rows,
           [24, 18, 70, 10, 15, 26])

# Sheet 2: star schema
rows = []
for t in ["dw.FactAidFlow", "dw.DimDate", "dw.DimDonor", "dw.DimRecipient", "dw.DimSector", "dw.DimFlowType", "dw.DimChannel"]:
    for c in meta[t]:
        desc, src, rule = D[t].get(c["column"], ("", "", ""))
        if not desc:
            raise SystemExit("missing description: " + t + "." + c["column"])
        src_full = src if src in ("-", "") or src.startswith("DAC-") or src == "file name" else CRS + ": " + src
        rows.append([t, c["column"], c["type"], c["key"], "yes" if c["nullable"] == "YES" else "no", desc, src_full, rule])
sheet(wb, "Star schema", ["Table", "Column", "Data type", "Key", "Nullable", "Description", "Source column", "Transformation"],
      rows, [18, 24, 15, 6, 9, 60, 34, 38], group_col=0)

# Sheet 3: cleaned staging + lookups
rows = []
for c in meta["stg.CRS_Clean"]:
    name = c["column"]
    if name in ("CleanRowID", "LoadDateTime"):
        src, rule = ("-", "IDENTITY" if name == "CleanRowID" else "default SYSDATETIME()")
        desc = "Row id in the cleaned staging table." if name == "CleanRowID" else "When the row was cleaned."
    else:
        src, rule = CLEAN_SRC[name]
        info = oecd.get(src.lower())
        # derived columns reuse the description we wrote for the star schema
        star = [D[t][name][0] for t in D if name in D[t]]
        if name == "SourceFile":
            desc = "Name of the CRS yearly file the row came from."
        elif name in ("DonorType", "SectorGroupCode", "SectorName", "IsCommitmentBlank", "IsDisbursementBlank") and star:
            desc = star[0]
        else:
            desc = info[1] if info else (star[0] if star else "")
        src = CRS + ": " + src if src != "file name" else "file name"
    rows.append(["stg.CRS_Clean", name, c["type"], c["key"], "yes" if c["nullable"] == "YES" else "no", desc, src, rule])
LK = {"stg.Lkp_AidType": "Co-operation modalities", "stg.Lkp_FinanceType": "Type of finance", "stg.Lkp_Category": "Type of flow",
      "stg.Lkp_BiMulti": "Bi_Multi", "stg.Lkp_DonorGroup": "Donor", "stg.Lkp_ChannelCategory": "Channel code"}
for t, sh in LK.items():
    for c in meta[t]:
        rows.append([t, c["column"], c["type"], c["key"], "yes" if c["nullable"] == "YES" else "no",
                     "Code" if c["key"] == "PK" else "Label / group", "DAC-CRS-CODES.xlsx, sheet " + sh,
                     "heading and blank rows dropped (Conditional Split), trimmed"])
for t in ["stg.CRS_Reject"]:
    for c in meta[t]:
        rows.append([t, c["column"], c["type"], c["key"], "yes" if c["nullable"] == "YES" else "no", OTHER[t][c["column"]], "-", "-"])
sheet(wb, "Staging", ["Table", "Column", "Data type", "Key", "Nullable", "Description", "Source column", "Transformation"],
      rows, [22, 24, 15, 6, 9, 60, 40, 38], group_col=0)

# Sheet 4: raw source columns with the OECD's own description
rows = []
for c in meta["stg.CRS_Raw"]:
    name = c["column"]
    if name in ("SourceFile", "LoadDateTime"):
        rows.append([name, c["type"], "-", "Added by SSIS" if name == "SourceFile" else "default SYSDATETIME()"])
        continue
    label, desc = oecd.get(name.lower(), ("", ""))
    rows.append([name, c["type"], label, desc])
sheet(wb, "Raw source columns", ["Column (stg.CRS_Raw)", "Staging type", "OECD variable name", "OECD description (first sentence)"],
      rows, [24, 15, 34, 100])

# Sheet 5: ETL audit
rows = []
for t in ["etl.Run", "etl.LoadLog"]:
    for c in meta[t]:
        rows.append([t, c["column"], c["type"], c["key"], "yes" if c["nullable"] == "YES" else "no", OTHER[t][c["column"]]])
sheet(wb, "ETL audit", ["Table", "Column", "Data type", "Key", "Nullable", "Description"], rows, [16, 18, 15, 6, 9, 80], group_col=0)

wb.properties.title = "Following the Aid - Data dictionary"
wb.properties.creator = "Yessin Cheikhrouhou, Nour Douzi"
wb.save(OUT)
print("written", OUT)
