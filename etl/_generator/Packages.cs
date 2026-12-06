using System;
using System.Collections.Generic;
using System.Data.SqlClient;
using System.IO;
using System.Linq;
using Microsoft.SqlServer.Dts.Runtime;
using Microsoft.SqlServer.Dts.Pipeline.Wrapper;
using RT = Microsoft.SqlServer.Dts.Runtime.Wrapper;
using DataType = Microsoft.SqlServer.Dts.Runtime.Wrapper.DataType;

public static class Packages
{
    public static string DataRaw;          // absolute path of data_raw (design-time value of $Project::DataRawFolder)
    public static string ProfilingCsv;     // etl/profiling/column_widths.csv
    const string DbConn = "Data Source=localhost;Initial Catalog=AidDW;Integrated Security=True;TrustServerCertificate=True";

    // TRIM(REPLACENULL([raw_X],"")) : blank-safe trimmed text of a raw staging column
    static string T(string c) { return "TRIM(REPLACENULL([raw_" + c + "],\"\"))"; }
    static string NullIfBlank(string c, string cast, string nullType)
    {
        return T(c) + " == \"\" ? NULL(" + nullType + ") : " + cast + T(c);
    }

    static Dictionary<string, int> StagingWidths()
    {
        var d = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        using (var cn = new SqlConnection(DbConn))
        {
            cn.Open();
            var cmd = new SqlCommand("SELECT COLUMN_NAME, CHARACTER_MAXIMUM_LENGTH FROM INFORMATION_SCHEMA.COLUMNS " +
                                     "WHERE TABLE_SCHEMA='stg' AND TABLE_NAME='CRS_Raw' AND COLUMN_NAME NOT IN ('SourceFile','LoadDateTime')", cn);
            using (var r = cmd.ExecuteReader()) while (r.Read()) d[r.GetString(0)] = r.GetInt32(1);
        }
        return d;
    }

    // =====================================================================================
    // 01_Load_Staging : six CRS text files -> stg.CRS_Raw (bad lines -> stg.CRS_Reject)
    // =====================================================================================
    public static Package LoadStaging()
    {
        var p = Kit.NewPackage("01_Load_Staging", "Loads every 'CRS yyyy data.txt' file from the data_raw folder into stg.CRS_Raw. Lines the parser cannot read go to stg.CRS_Reject.");
        var db = Kit.AddDbConnection(p);
        var keep = StagingWidths();

        // flat file connection: 102 pipe-delimited, quoted columns, UTF-8
        var ff = p.Connections.Add("FLATFILE");
        ff.Name = "CRS yearly file";
        ff.Description = "One OECD CRS bulk file (pipe-delimited, UTF-8). The path is set by the Foreach loop.";
        var firstFile = Directory.GetFiles(DataRaw, "CRS * data.txt").OrderBy(f => f).First();
        ff.ConnectionString = firstFile;
        ff.Properties["Format"].SetValue(ff, "Delimited");
        ff.Properties["ColumnNamesInFirstDataRow"].SetValue(ff, true);
        ff.Properties["CodePage"].SetValue(ff, 65001);
        ff.Properties["Unicode"].SetValue(ff, false);
        ff.Properties["TextQualifier"].SetValue(ff, "\"");
        ff.Properties["HeaderRowDelimiter"].SetValue(ff, "\r\n");
        ff.SetExpression("ConnectionString", "@[User::CurrentFile]");
        var ffi = (RT.IDTSConnectionManagerFlatFile100)ff.InnerObject;
        var lines = File.ReadAllLines(ProfilingCsv).Skip(1).Select(l => l.Split(',')).ToList();
        var unused = new HashSet<string>();
        for (int i = 0; i < lines.Count; i++)
        {
            string name = lines[i][1];
            int maxLen = int.Parse(lines[i][3]);
            var c = ffi.Columns.Add();
            c.ColumnType = "Delimited";
            c.ColumnDelimiter = i == lines.Count - 1 ? "\r\n" : "|";
            c.DataType = RT.DataType.DT_STR;
            c.TextQualified = true;
            if (keep.ContainsKey(name)) c.MaximumWidth = Math.Min(8000, Math.Max(10, maxLen * 2));
            else { c.MaximumWidth = 50; unused.Add("src_" + name); }   // not loaded: read narrow, truncation ignored
            ((RT.IDTSName100)c).Name = "src_" + name;
        }

        p.Variables.Add("CurrentFile", false, "User", firstFile);
        var vName = p.Variables.Add("CurrentFileName", false, "User", "");
        vName.EvaluateAsExpression = true;
        vName.Expression = "RIGHT(@[User::CurrentFile], FINDSTRING(REVERSE(@[User::CurrentFile]), \"\\\\\", 1) - 1)";
        Kit.AddIntVar(p, "RowsRead");
        Kit.AddIntVar(p, "RowsRejected");

        var truncate = Kit.AddSqlTask(p, db, "SQL - Empty staging tables", "TRUNCATE TABLE stg.CRS_Raw;\r\nTRUNCATE TABLE stg.CRS_Reject;");

        var loop = (ForEachLoop)p.Executables.Add("STOCK:FOREACHLOOP");
        loop.Name = "FELC - Each CRS file in data_raw";
        ForEachEnumeratorInfo fileEnum = null;
        foreach (ForEachEnumeratorInfo info in Kit.App.ForEachEnumeratorInfos)
            if (info.Name.IndexOf("File", StringComparison.OrdinalIgnoreCase) >= 0 && info.Name.IndexOf("Azure", StringComparison.OrdinalIgnoreCase) < 0
                && info.Name.IndexOf("Data Lake", StringComparison.OrdinalIgnoreCase) < 0) { fileEnum = info; break; }
        var eh = fileEnum.CreateNew();
        eh.Properties["Directory"].SetValue(eh, DataRaw);
        eh.Properties["FileSpec"].SetValue(eh, "CRS * data.txt");
        eh.Properties["FileNameRetrieval"].SetValue(eh, 0);
        eh.SetExpression("Directory", "@[$Project::DataRawFolder]");
        loop.ForEachEnumerator = eh;
        var vm = loop.VariableMappings.Add();
        vm.VariableName = "User::CurrentFile";
        vm.ValueIndex = 0;
        Kit.Then(p, truncate, loop);

        TaskHost dft;
        var pipe = Kit.AddDataFlow(loop, "DFT - Load CRS file into staging", out dft);
        var src = Kit.FlatFileSource(pipe, ff, "FF_SRC - CRS yearly file");
        foreach (IDTSOutputColumn100 oc in Kit.MainOut(src).OutputColumnCollection)
            if (unused.Contains(oc.Name)) oc.TruncationRowDisposition = DTSRowDisposition.RD_IgnoreFailure;

        var cntRead = Kit.RowCount(pipe, "CNT - Rows read", "RowsRead", Kit.MainOut(src));
        var conv = Kit.DataConvert(pipe, "DC - Text to Unicode", Kit.MainOut(cntRead), vc =>
        {
            if (!vc.Name.StartsWith("src_")) return null;
            string b = vc.Name.Substring(4);
            int w;
            return keep.TryGetValue(b, out w) ? new Col(b, null, DataType.DT_WSTR, w) : null;
        });
        var addFile = Kit.DerivedColumn(pipe, "DER - Add source file name", Kit.MainOut(conv),
            new Col("SourceFile", "@[User::CurrentFileName]", DataType.DT_WSTR, 260));
        Kit.OleDbDest(pipe, db, "OLE_DST - stg.CRS_Raw", "[stg].[CRS_Raw]", Kit.MainOut(addFile));

        // error path: unreadable lines
        var cntBad = Kit.RowCount(pipe, "CNT - Rejected lines", "RowsRejected", Kit.ErrorOut(src));
        var badConv = Kit.DataConvert(pipe, "DC - Raw line to Unicode", Kit.MainOut(cntBad), vc =>
            vc.Name == "Flat File Source Error Output Column" ? new Col("RawLine", null, DataType.DT_NTEXT) : null);
        var badFile = Kit.DerivedColumn(pipe, "DER - File name of rejected line", Kit.MainOut(badConv),
            new Col("SourceFile", "@[User::CurrentFileName]", DataType.DT_WSTR, 260));
        Kit.OleDbDest(pipe, db, "OLE_DST - stg.CRS_Reject", "[stg].[CRS_Reject]", Kit.MainOut(badFile));

        var log = Kit.AddSqlTaskExpr(loop, db, "SQL - Log row counts",
            Kit.LogExpr("01_Load_Staging", "\"Load \" + @[User::CurrentFileName]", "stg.CRS_Raw",
                        "@[User::RowsRead] + @[User::RowsRejected]", "@[User::RowsRead]", "@[User::RowsRejected]", "0"));
        Kit.Then(loop, dft, log);
        return p;
    }

    // =====================================================================================
    // 02_Load_Lookups : OECD code lists (Excel) -> stg.Lkp_*
    // =====================================================================================
    public static Package LoadLookups()
    {
        var p = Kit.NewPackage("02_Load_Lookups", "Reads the code lists we need from the OECD workbook DAC-CRS-CODES.xlsx into the stg.Lkp_* tables.");
        var db = Kit.AddDbConnection(p);
        var xl = p.Connections.Add("EXCEL");
        xl.Name = "OECD code lists (Excel)";
        string xlPath = Path.Combine(DataRaw, "DAC-CRS-CODES.xlsx");
        xl.ConnectionString = "Provider=Microsoft.ACE.OLEDB.16.0;Data Source=" + xlPath + ";Extended Properties=\"Excel 12.0 XML;HDR=NO;IMEX=1\";";
        xl.SetExpression("ExcelFilePath", "@[$Project::DataRawFolder] + \"\\\\DAC-CRS-CODES.xlsx\"");
        // the 9 data flows share one open workbook; several parallel opens made the Excel driver
        // fail at validation when the package ran inside Visual Studio
        xl.Properties["RetainSameConnection"].SetValue(xl, true);
        Kit.AddIntVar(p, "RowsRead");
        Kit.AddIntVar(p, "RowsInserted");
        Kit.AddIntVar(p, "RowsFiltered");

        Executable prev = Kit.AddSqlTask(p, db, "SQL - Empty lookup tables",
            "TRUNCATE TABLE stg.Lkp_BiMulti;\r\nTRUNCATE TABLE stg.Lkp_Category;\r\nTRUNCATE TABLE stg.Lkp_FinanceType;\r\nTRUNCATE TABLE stg.Lkp_AidType;\r\nTRUNCATE TABLE stg.Lkp_ChannelCategory;\r\nTRUNCATE TABLE stg.Lkp_DonorGroup;");

        Action<string, string, string, string, string, Col[]> flow = (title, sheetSql, skipName, skipExpr, table, cols) =>
        {
            TaskHost dft;
            var pipe = Kit.AddDataFlow(p, "DFT - " + title, out dft);
            dft.DelayValidation = true;
            var src = Kit.ExcelSource(pipe, xl, "XL_SRC - " + title, sheetSql);
            var cnt = Kit.RowCount(pipe, "CNT - Rows read", "RowsRead", Kit.MainOut(src));
            var split = Kit.ConditionalSplit(pipe, "CSPL - Drop " + skipName, Kit.MainOut(cnt), "Code rows", skipName, skipExpr);
            Kit.RowCount(pipe, "CNT - Rows dropped", "RowsFiltered", Kit.Out(split, skipName));
            var der = Kit.DerivedColumn(pipe, "DER - Clean code and name", Kit.Out(split, "Code rows"), cols);
            var cntIns = Kit.RowCount(pipe, "CNT - Rows inserted", "RowsInserted", Kit.MainOut(der));
            Kit.OleDbDest(pipe, db, "OLE_DST - " + table, table, Kit.MainOut(cntIns));
            var log = Kit.AddSqlTaskExpr(p, db, "SQL - Log " + title,
                Kit.LogExpr("02_Load_Lookups", "\"" + title + "\"", table.Replace("[", "").Replace("]", ""),
                            "@[User::RowsRead]", "@[User::RowsInserted]", "0", "@[User::RowsFiltered]"));
            Kit.Then(p, prev, dft);
            Kit.Then(p, dft, log);
            prev = log;
        };

        flow("Collaboration types (Bi_Multi)", "SELECT F1, Left(F2, 200) AS F2 FROM [Bi_Multi$A2:B9]",
             "blank rows", "ISNULL([F1])", "[stg].[Lkp_BiMulti]", new[] {
                new Col("BiMultiCode", "(DT_UI1)TRIM((DT_WSTR,20)[F1])", DataType.DT_UI1),
                new Col("BiMultiName", "SUBSTRING(TRIM((DT_WSTR,255)[F2]), 1, 200)", DataType.DT_WSTR, 200) });

        flow("Flow categories", "SELECT F1, F2 FROM [Type of flow$A2:B10]",
             "blank rows", "ISNULL([F1])", "[stg].[Lkp_Category]", new[] {
                new Col("CategoryCode", "(DT_I2)TRIM((DT_WSTR,20)[F1])", DataType.DT_I2),
                new Col("CategoryName", "SUBSTRING(TRIM((DT_WSTR,255)[F2]), 1, 200)", DataType.DT_WSTR, 200) });

        flow("Finance types", "SELECT F2, F3 FROM [Type of finance$A3:C100]",
             "headings and blank rows", "ISNULL([F3]) || ISNULL([F2])", "[stg].[Lkp_FinanceType]", new[] {
                new Col("FinanceTypeCode", "(DT_I2)TRIM((DT_WSTR,20)[F3])", DataType.DT_I2),
                new Col("FinanceTypeName", "SUBSTRING(TRIM((DT_WSTR,255)[F2]), 1, 200)", DataType.DT_WSTR, 200) });

        flow("Aid types", "SELECT F2, F3, Left(F4, 200) AS F4 FROM [Co-operation modalities$A3:D37]",
             "category headings and blank rows", "ISNULL([F2]) && ISNULL([F3])", "[stg].[Lkp_AidType]", new[] {
                new Col("AidTypeCode", "TRIM(ISNULL([F2]) ? (DT_WSTR,20)[F3] : (DT_WSTR,20)[F2])", DataType.DT_WSTR, 10),
                new Col("AidTypeName", "SUBSTRING(TRIM((DT_WSTR,255)[F4]), 1, 200)", DataType.DT_WSTR, 200) });

        // the Donor sheet has four lists side by side; each one becomes a donor group
        foreach (var g in new[] { new[] { "A4:A60", "DAC member" }, new[] { "F4:F120", "Multilateral organisation" },
                                  new[] { "K4:K60", "Non-DAC country" }, new[] { "P4:P80", "Private donor" } })
        {
            flow("Donor list - " + g[1], "SELECT F1 FROM [Donor$" + g[0] + "]",
                 "blank rows", "ISNULL([F1])", "[stg].[Lkp_DonorGroup]", new[] {
                    new Col("DonorCode", "(DT_I4)TRIM((DT_WSTR,20)[F1])", DataType.DT_I4),
                    new Col("DonorGroup", "\"" + g[1] + "\"", DataType.DT_WSTR, 40) });
        }

        string id = "TRIM((DT_WSTR,20)[F2])";
        flow("Channel categories", "SELECT F1, F2, Left(F5, 100) AS F5 FROM [Channel code$A8:E420]",
             // a category is its own parent; 46000 (regional banks) is too but belongs to 4xxxx, universities use 51000
             "individual channels", "ISNULL([F1]) || ISNULL([F2]) || TRIM((DT_WSTR,20)[F1]) != " + id +
                                    " || (RIGHT(" + id + ", 4) != \"0000\" && LEFT(" + id + ", 1) != \"5\")",
             "[stg].[Lkp_ChannelCategory]", new[] {
                new Col("ChannelCategoryCode", "(DT_I4)" + id, DataType.DT_I4),
                new Col("ChannelCategoryName", "REPLACE(REPLACE(UPPER(SUBSTRING(TRIM((DT_WSTR,255)[F5]), 1, 1)) + LOWER(SUBSTRING(TRIM((DT_WSTR,255)[F5]), 2, 99)), \"(ngos)\", \"(NGOs)\"), \"(ppps)\", \"(PPPs)\")", DataType.DT_WSTR, 100) });
        return p;
    }

    // =====================================================================================
    // 03_Clean_Staging : stg.CRS_Raw -> stg.CRS_Clean (MENA only, typed, defaults, no duplicates)
    // =====================================================================================
    public static Package CleanStaging()
    {
        var p = Kit.NewPackage("03_Clean_Staging", "Keeps the MENA rows, applies the cleaning rules, converts the text columns to proper types and removes exact duplicates. Result: stg.CRS_Clean.");
        var db = Kit.AddDbConnection(p);
        foreach (var v in new[] { "RowsRead", "RowsOutOfScope", "RowsMultiInflow", "RowsRejected", "RowsInserted" })
            Kit.AddIntVar(p, v);
        var truncate = Kit.AddSqlTask(p, db, "SQL - Empty stg.CRS_Clean", "TRUNCATE TABLE stg.CRS_Clean;");

        var rawCols = StagingWidths().Keys.ToList();
        string sql = "SELECT SourceFile,\r\n       " + string.Join(",\r\n       ", rawCols.Select(c => "[" + c + "] AS [raw_" + c + "]")) + "\r\nFROM stg.CRS_Raw;";

        TaskHost dft;
        var pipe = Kit.AddDataFlow(p, "DFT - Clean and type MENA rows", out dft);
        var src = Kit.OleDbSource(pipe, db, "OLE_SRC - stg.CRS_Raw", sql);
        var cnt = Kit.RowCount(pipe, "CNT - Rows read", "RowsRead", Kit.MainOut(src));
        var split = Kit.ConditionalSplit(pipe, "CSPL - Keep MENA scope", Kit.MainOut(cnt), "MENA rows",
            "Outside MENA", T("RegionName") + " != \"Middle East\" && " + T("RegionName") + " != \"North of Sahara\"",
            "Multilateral inflows (Bi_Multi 2)", T("Bi_Multi") + " == \"2\"");
        Kit.RowCount(pipe, "CNT - Outside MENA", "RowsOutOfScope", Kit.Out(split, "Outside MENA"));
        Kit.RowCount(pipe, "CNT - Multilateral inflows", "RowsMultiInflow", Kit.Out(split, "Multilateral inflows"));

        string dd = T("DEDonorcode");
        // donor family from the OECD "Data Explorer" donor code (DEDonorcode): ISO-3 for countries,
        // prefixes for multilaterals. 9OTH002/003/020 = BADEA, Arab Fund (AFESD), OPEC Fund.
        string donorType = "LEN(" + dd + ") == 3 ? \"Bilateral (country)\" : " +
                           "LEFT(" + dd + ", 3) == \"1UN\" ? \"United Nations\" : " +
                           "LEFT(" + dd + ", 3) == \"5WB\" ? \"World Bank Group\" : " +
                           "LEFT(" + dd + ", 3) == \"4EU\" ? \"EU institutions\" : " +
                           "LEFT(" + dd + ", 4) == \"5IMF\" ? \"IMF\" : " +
                           "LEFT(" + dd + ", 4) == \"5RDB\" || LEFT(" + dd + ", 4) == \"5AFD\" || LEFT(" + dd + ", 4) == \"5IDB\" ? \"Regional development banks\" : " +
                           dd + " == \"9OTH002\" || " + dd + " == \"9OTH003\" || " + dd + " == \"9OTH020\" ? \"Arab & OPEC funds\" : " +
                           "LEFT(" + dd + ", 5) == \"9PRIV\" || LEFT(" + dd + ", 4) == \"9PLG\" ? \"Private foundations & lotteries\" : " +
                           "\"Other multilateral funds\"";
        string s = T("SectorName");
        string tok = "SUBSTRING(" + s + " + \" \", 1, FINDSTRING(" + s + " + \" \", \" \", 1) - 1)";
        string hasPrefix = "(FINDSTRING(" + tok + ", \".\", 1) > 0 && (LEFT(" + s + ", 1) == \"I\" || LEFT(" + s + ", 1) == \"V\"))";
        // rule 13: some titles carry broken HTML entities ("&quot," "&#34," with a comma instead of ";")
        // and Excel error values or a lone "-" instead of a title
        string title = T("ProjectTitle");
        foreach (var e in new[] { new[] { "&quot,", "\\\"" }, new[] { "&#34,", "\\\"" }, new[] { "&#39,", "'" }, new[] { "&amp,", "&" },
                                  new[] { "&quot;", "\\\"" }, new[] { "&#34;", "\\\"" }, new[] { "&#39;", "'" }, new[] { "&amp;", "&" } })
            title = "REPLACE(" + title + ", \"" + e[0] + "\", \"" + e[1] + "\")";
        title = "REPLACE(" + title + ", \"\\\"\\\"\", \"\\\"\")";   // the source also doubles quotes CSV-style: "" -> "
        Func<string, string> usable = t => "(" + t + " != \"\" && " + t + " != \"-\" && " + t + " != \"--\" && " + t + " != \".\" && LEFT(" + t +
                                            ", 6) != \"#NAME?\" && LEFT(" + t + ", 7) != \"#VALUE!\" && LEFT(" + t + ", 5) != \"#REF!\")";
        Func<string, string, Col> money = (name, raw) =>
            new Col(name, T(raw) + " == \"\" ? (DT_NUMERIC,19,6)0 : (DT_NUMERIC,19,6)" + T(raw), DataType.DT_NUMERIC, 0, 19, 6, true);
        Func<string, string, Col> marker = (name, raw) => new Col(name, NullIfBlank(raw, "(DT_UI1)", "DT_UI1"), DataType.DT_UI1, 0, 0, 0, true);
        Func<string, Col> date = raw => new Col(raw, NullIfBlank(raw, "(DT_DBDATE)", "DT_DBDATE"), DataType.DT_DBDATE, 0, 0, 0, true);

        var clean = new List<Col> {
            new Col("ReportingYear", "(DT_I2)" + T("Year"), DataType.DT_I2, 0, 0, 0, true),
            new Col("DonorCode", "(DT_I4)" + T("DonorCode"), DataType.DT_I4, 0, 0, 0, true),
            new Col("DonorISOCode", NullIfBlank("DEDonorcode", "", "DT_WSTR,20"), DataType.DT_WSTR, 20, 0, 0, true),
            new Col("DonorName", T("DonorName"), DataType.DT_WSTR, 100, 0, 0, true),
            new Col("DonorType", donorType, DataType.DT_WSTR, 40, 0, 0, true),
            new Col("AgencyCode", T("AgencyCode") + " == \"\" ? 0 : (DT_I4)" + T("AgencyCode"), DataType.DT_I4, 0, 0, 0, true),
            new Col("AgencyName", T("AgencyName") + " == \"\" ? \"Unspecified agency\" : " + T("AgencyName"), DataType.DT_WSTR, 150, 0, 0, true),
            new Col("RecipientCode", "(DT_I4)" + T("RecipientCode"), DataType.DT_I4, 0, 0, 0, true),
            new Col("RecipientISOCode", NullIfBlank("DERecipientcode", "", "DT_WSTR,10"), DataType.DT_WSTR, 10, 0, 0, true),
            new Col("RecipientName", T("RecipientName"), DataType.DT_WSTR, 60, 0, 0, true),
            new Col("RegionCode", NullIfBlank("RegionCode", "(DT_I4)", "DT_I4"), DataType.DT_I4, 0, 0, 0, true),
            new Col("RegionName", T("RegionName"), DataType.DT_WSTR, 50, 0, 0, true),
            new Col("IncomeGroupName", T("IncomegroupName") + " == \"\" ? \"Unspecified\" : " + T("IncomegroupName"), DataType.DT_WSTR, 50, 0, 0, true),
            new Col("CategoryCode", "(DT_I2)" + T("Category"), DataType.DT_I2, 0, 0, 0, true),
            new Col("FlowCode", "(DT_I2)" + T("FlowCode"), DataType.DT_I2, 0, 0, 0, true),
            new Col("FlowName", T("FlowName"), DataType.DT_WSTR, 60, 0, 0, true),
            new Col("FinanceTypeCode", "(DT_I2)" + T("Finance_T"), DataType.DT_I2, 0, 0, 0, true),
            new Col("AidTypeCode", T("Aid_T") + " == \"\" ? \"UNK\" : " + T("Aid_T"), DataType.DT_WSTR, 10, 0, 0, true),
            new Col("BiMultiCode", NullIfBlank("Bi_Multi", "(DT_UI1)", "DT_UI1"), DataType.DT_UI1, 0, 0, 0, true),
            new Col("PurposeCode", "(DT_I4)" + T("PurposeCode"), DataType.DT_I4, 0, 0, 0, true),
            new Col("PurposeName", T("PurposeName"), DataType.DT_WSTR, 120, 0, 0, true),
            // a blank sector code is rebuilt from the purpose code: its first 3 digits are the sector (99810 -> 998)
            new Col("SectorCode", T("SectorCode") + " == \"\" ? (DT_I4)" + T("PurposeCode") + " / 100 : (DT_I4)" + T("SectorCode"),
                    DataType.DT_I4, 0, 0, 0, true),
            new Col("SectorName", s + " == \"\" ? \"Unspecified sector\" : " + hasPrefix + " ? TRIM(SUBSTRING(" + s + ", LEN(" + tok + ") + 2, 100)) : " + s,
                    DataType.DT_WSTR, 100, 0, 0, true),
            new Col("SectorGroupCode", hasPrefix + " ? (DT_WSTR,10)" + tok + " : NULL(DT_WSTR,10)", DataType.DT_WSTR, 10, 0, 0, true),
            new Col("ChannelCode", T("ChannelCode") + " == \"\" ? 0 : (DT_I4)" + T("ChannelCode"), DataType.DT_I4, 0, 0, 0, true),
            new Col("ChannelName", T("ChannelName") + " == \"\" ? \"Unspecified channel\" : " + T("ChannelName"), DataType.DT_WSTR, 300, 0, 0, true),
            new Col("ParentChannelCode", NullIfBlank("ParentChannelCode", "(DT_I4)", "DT_I4"), DataType.DT_I4, 0, 0, 0, true),
            new Col("CrsID", NullIfBlank("CrsID", "", "DT_WSTR,30"), DataType.DT_WSTR, 30, 0, 0, true),
            new Col("ProjectNumber", NullIfBlank("ProjectNumber", "", "DT_WSTR,60"), DataType.DT_WSTR, 60, 0, 0, true),
            new Col("ProjectTitle", usable(title) + " ? " + title + " : " + usable(T("ShortDescription")) + " ? " +
                    T("ShortDescription") + " : \"Not provided\"", DataType.DT_WSTR, 400, 0, 0, true),
            date("CommitmentDate"), date("ExpectedStartDate"), date("CompletionDate"),
            money("USD_Commitment", "USD_Commitment"), money("USD_Disbursement", "USD_Disbursement"),
            money("USD_Received", "USD_Received"), money("USD_Commitment_Defl", "USD_Commitment_Defl"),
            money("USD_Disbursement_Defl", "USD_Disbursement_Defl"), money("USD_GrantEquiv", "USD_GrantEquiv"),
            new Col("IsCommitmentBlank", T("USD_Commitment") + " == \"\"", DataType.DT_BOOL, 0, 0, 0, true),
            new Col("IsDisbursementBlank", T("USD_Disbursement") + " == \"\"", DataType.DT_BOOL, 0, 0, 0, true),
            marker("GenderMarker", "Gender"), marker("EnvironmentMarker", "Environment"),
            marker("ClimateMitigationMarker", "ClimateMitigation"), marker("ClimateAdaptationMarker", "ClimateAdaptation"),
            marker("BiodiversityMarker", "Biodiversity"), marker("DesertificationMarker", "Desertification"),
            marker("NutritionMarker", "Nutrition"), marker("DisabilityMarker", "Disability"),
        };
        var der = Kit.DerivedColumn(pipe, "DER - Clean, default and convert", Kit.Out(split, "MENA rows"), clean.ToArray());

        // rows whose values cannot be converted
        var cntBad = Kit.RowCount(pipe, "CNT - Conversion errors", "RowsRejected", Kit.ErrorOut(der));
        var describe = Kit.DerivedColumn(pipe, "DER - Describe rejected row", Kit.MainOut(cntBad),
            new Col("RawLine", "(DT_NTEXT)(\"Year=\" + REPLACENULL([raw_Year],\"\") + \" | CrsID=\" + REPLACENULL([raw_CrsID],\"\") + \" | Donor=\" + REPLACENULL([raw_DonorCode],\"\") + \" | Recipient=\" + REPLACENULL([raw_RecipientCode],\"\") + \" | Commitment=\" + REPLACENULL([raw_USD_Commitment],\"\") + \" | Disbursement=\" + REPLACENULL([raw_USD_Disbursement],\"\") + \" | CommitmentDate=\" + REPLACENULL([raw_CommitmentDate],\"\"))", DataType.DT_NTEXT),
            new Col("RejectStage", "\"Type conversion\"", DataType.DT_WSTR, 50));
        Kit.OleDbDest(pipe, db, "OLE_DST - stg.CRS_Reject", "[stg].[CRS_Reject]", Kit.MainOut(describe));

        var cntIns = Kit.RowCount(pipe, "CNT - Rows inserted", "RowsInserted", Kit.MainOut(der));
        Kit.OleDbDest(pipe, db, "OLE_DST - stg.CRS_Clean", "[stg].[CRS_Clean]", Kit.MainOut(cntIns));

        var log1 = Kit.AddSqlTaskExpr(p, db, "SQL - Log scope filter and conversion",
            Kit.LogExpr("03_Clean_Staging", "\"Keep MENA rows and convert types\"", "stg.CRS_Clean",
                        "@[User::RowsRead]", "@[User::RowsInserted]", "@[User::RowsRejected]", "@[User::RowsOutOfScope] + @[User::RowsMultiInflow]"));

        // Exact duplicates are removed in the database: a Sort transformation over ~50 wide columns
        // spilled more than 1 GB to disk on our 8 GB laptop, ROW_NUMBER() does it in seconds.
        var allCols = new List<string> { "SourceFile" };
        allCols.AddRange(clean.Select(c => c.Name));
        string dedup =
            "DECLARE @before INT = (SELECT COUNT(*) FROM stg.CRS_Clean);\r\n\r\n" +
            "WITH numbered AS (\r\n    SELECT ROW_NUMBER() OVER (\r\n        PARTITION BY " + string.Join(", ", allCols) +
            "\r\n        ORDER BY CleanRowID) AS rn\r\n    FROM stg.CRS_Clean\r\n)\r\nDELETE FROM numbered WHERE rn > 1;\r\n\r\n" +
            "DECLARE @after INT = (SELECT COUNT(*) FROM stg.CRS_Clean);\r\n" +
            "DECLARE @removed INT = @before - @after;\r\n\r\n" +
            "EXEC etl.usp_LogStep @PackageName = N'03_Clean_Staging', @StepName = N'Remove exact duplicates',\r\n" +
            "     @TargetTable = N'stg.CRS_Clean', @RowsRead = @before, @RowsInserted = @after,\r\n" +
            "     @RowsRejected = 0, @RowsFilteredOut = @removed;";
        var dedupTask = Kit.AddSqlTask(p, db, "SQL - Remove exact duplicates", dedup);
        Kit.Then(p, truncate, dft);
        Kit.Then(p, dft, log1);
        Kit.Then(p, log1, dedupTask);
        return p;
    }

    // =====================================================================================
    // Dimension packages (04-08): source -> [extra steps] -> "already loaded?" lookup -> insert new members
    // =====================================================================================
    static Package Dimension(string name, string description, string table, string sourceSql,
                             Func<MainPipe, ConnectionManager, IDTSOutput100, IDTSOutput100> steps,
                             string existingSql, string[] joins)
    {
        var p = Kit.NewPackage(name, description);
        var db = Kit.AddDbConnection(p);
        Kit.AddIntVar(p, "RowsRead");
        Kit.AddIntVar(p, "RowsInserted");
        Kit.AddIntVar(p, "RowsExisting");
        string shortTable = table.Replace("[", "").Replace("]", "");

        TaskHost dft;
        var pipe = Kit.AddDataFlow(p, "DFT - Load " + shortTable, out dft);
        var src = Kit.OleDbSource(pipe, db, "OLE_SRC - Members from stg.CRS_Clean", sourceSql);
        var cnt = Kit.RowCount(pipe, "CNT - Rows read", "RowsRead", Kit.MainOut(src));
        var upstream = steps == null ? Kit.MainOut(cnt) : steps(pipe, db, Kit.MainOut(cnt));
        var lkp = Kit.Lookup(pipe, db, "LKP - Already in " + shortTable + "?", upstream, existingSql, joins, new string[0], false);
        Kit.RowCount(pipe, "CNT - Already loaded", "RowsExisting", Kit.Out(lkp, "Lookup Match Output"));
        var cntNew = Kit.RowCount(pipe, "CNT - New members", "RowsInserted", Kit.Out(lkp, "Lookup No Match Output"));
        Kit.OleDbDest(pipe, db, "OLE_DST - " + shortTable, table, Kit.MainOut(cntNew));

        var log = Kit.AddSqlTaskExpr(p, db, "SQL - Log row counts",
            Kit.LogExpr(name, "\"Load " + shortTable + "\"", shortTable, "@[User::RowsRead]", "@[User::RowsInserted]", "0", "@[User::RowsExisting]"));
        Kit.Then(p, dft, log);
        return p;
    }

    static string Latest(string cols, string partition, string order = "ReportingYear DESC, CleanRowID DESC")
    {
        return "WITH ranked AS (\r\n    SELECT " + cols + ",\r\n           ROW_NUMBER() OVER (PARTITION BY " + partition + " ORDER BY " + order + ") AS rn\r\n" +
               "    FROM stg.CRS_Clean\r\n)\r\nSELECT " + cols + "\r\nFROM ranked\r\nWHERE rn = 1;";
    }

    public static Package DimDonor()
    {
        return Dimension("04_Load_DimDonor", "Donors and their agencies. One row per DonorCode + AgencyCode, names taken from the most recent year.",
            "[dw].[DimDonor]",
            Latest("DonorCode, AgencyCode, DonorISOCode, DonorName, AgencyName, DonorType", "DonorCode, AgencyCode"),
            (pipe, db, up) =>
            {
                var l = Kit.Lookup(pipe, db, "LKP - Official donor group", up, "SELECT DonorCode, DonorGroup FROM stg.Lkp_DonorGroup",
                    new[] { "DonorCode=DonorCode" }, new[] { "lkp_DonorGroup=DonorGroup:40" }, true);
                return Kit.MainOut(Kit.DerivedColumn(pipe, "DER - Donor group", Kit.Out(l, "Lookup Match Output"),
                    new Col("DonorGroup", "REPLACENULL([lkp_DonorGroup], \"Not in OECD donor list\")", DataType.DT_WSTR, 40)));
            },
            "SELECT DonorCode, AgencyCode FROM dw.DimDonor", new[] { "DonorCode=DonorCode", "AgencyCode=AgencyCode" });
    }

    public static Package DimRecipient()
    {
        string iso = "REPLACENULL([RecipientISOCode], \"\")";
        string regional = "FINDSTRING([RecipientName], \"regional\", 1) > 0";
        return Dimension("05_Load_DimRecipient", "Recipient countries and regional buckets of the MENA scope, with map names and sub-regions.",
            "[dw].[DimRecipient]",
            Latest("RecipientCode, RecipientISOCode, RecipientName, RegionCode, RegionName, IncomeGroupName", "RecipientCode"),
            (pipe, db, up) => Kit.MainOut(Kit.DerivedColumn(pipe, "DER - Map name and sub-region", up,
                new Col("MapCountryName", regional + " ? NULL(DT_WSTR,60) : " + iso + " == \"PSE\" ? \"Palestine\" : " + iso + " == \"SYR\" ? \"Syria\" : [RecipientName]", DataType.DT_WSTR, 60),
                new Col("SubRegion", iso + " != \"\" && FINDSTRING(\"DZA LBY MAR TUN\", " + iso + ", 1) > 0 ? \"Maghreb\" : " +
                                     iso + " != \"\" && FINDSTRING(\"EGY JOR LBN PSE SYR IRQ\", " + iso + ", 1) > 0 ? \"Mashreq\" : " +
                                     iso + " != \"\" && FINDSTRING(\"YEM IRN\", " + iso + ", 1) > 0 ? \"Other Middle East\" : \"Regional / unspecified\"", DataType.DT_WSTR, 30),
                new Col("IsRegionalBucket", regional, DataType.DT_BOOL),
                new Col("IsTunisia", iso + " == \"TUN\"", DataType.DT_BOOL))),
            "SELECT RecipientCode FROM dw.DimRecipient", new[] { "RecipientCode=RecipientCode" });
    }

    public static Package DimSector()
    {
        string g = "REPLACENULL([SectorGroupCode], \"\") + \".\"";
        string roman = "SUBSTRING(" + g + ", 1, FINDSTRING(" + g + ", \".\", 1) - 1)";
        string pillar = roman + " == \"I\" ? \"I. Social Infrastructure & Services\" : " + roman + " == \"II\" ? \"II. Economic Infrastructure & Services\" : " +
                        roman + " == \"III\" ? \"III. Production Sectors\" : " + roman + " == \"IV\" ? \"IV. Multi-Sector / Cross-Cutting\" : " +
                        roman + " == \"VI\" ? \"VI. Commodity Aid / General Programme Assistance\" : " + roman + " == \"VII\" ? \"VII. Action Relating to Debt\" : " +
                        roman + " == \"VIII\" ? \"VIII. Humanitarian Aid\" : " + roman + " == \"IX\" ? \"IX. Unallocated / Unspecified\" : " +
                        // purposes without a numbering prefix in the source
                        "REPLACENULL([SectorCode], 0) == 910 ? \"Administrative Costs of Donors\" : " +
                        "REPLACENULL([SectorCode], 0) == 930 ? \"Refugees in Donor Countries\" : " +
                        "REPLACENULL([SectorCode], 0) == 998 ? \"IX. Unallocated / Unspecified\" : \"Other\"";
        return Dimension("06_Load_DimSector", "CRS purpose codes with their sector and sector pillar (I. Social infrastructure ... IX. Unallocated).",
            "[dw].[DimSector]",
            Latest("PurposeCode, PurposeName, SectorCode, SectorName, SectorGroupCode", "PurposeCode"),
            (pipe, db, up) => Kit.MainOut(Kit.DerivedColumn(pipe, "DER - Sector pillar", up,
                new Col("SectorPillar", pillar, DataType.DT_WSTR, 60))),
            "SELECT PurposeCode FROM dw.DimSector", new[] { "PurposeCode=PurposeCode" });
    }

    public static Package DimFlowType()
    {
        string f = "[FinanceTypeCode]";
        string instrument = f + " < 400 ? \"Grant\" : (" + f + " >= 420 && " + f + " < 430) || (" + f + " >= 4220 && " + f + " < 4230) ? \"Debt instrument\" : " +
                            f + " >= 430 && " + f + " < 500 ? \"Mezzanine finance\" : " + f + " >= 500 && " + f + " < 600 ? \"Equity\" : " +
                            f + " >= 600 && " + f + " < 700 ? \"Debt relief\" : " + f + " >= 1000 && " + f + " < 1200 ? \"Guarantee\" : \"Other\"";
        return Dimension("07_Load_DimFlowType", "Combinations of flow category, flow, finance type and aid type, with labels from the OECD code lists.",
            "[dw].[DimFlowType]",
            Latest("CategoryCode, FlowCode, FlowName, FinanceTypeCode, AidTypeCode", "CategoryCode, FlowCode, FinanceTypeCode, AidTypeCode"),
            (pipe, db, up) =>
            {
                var l1 = Kit.Lookup(pipe, db, "LKP - Category name", up, "SELECT CategoryCode, CategoryName FROM stg.Lkp_Category",
                    new[] { "CategoryCode=CategoryCode" }, new[] { "lkp_CategoryName=CategoryName:200" }, true);
                var l2 = Kit.Lookup(pipe, db, "LKP - Finance type name", Kit.Out(l1, "Lookup Match Output"), "SELECT FinanceTypeCode, FinanceTypeName FROM stg.Lkp_FinanceType",
                    new[] { "FinanceTypeCode=FinanceTypeCode" }, new[] { "lkp_FinanceTypeName=FinanceTypeName:200" }, true);
                var l3 = Kit.Lookup(pipe, db, "LKP - Aid type name", Kit.Out(l2, "Lookup Match Output"), "SELECT AidTypeCode, AidTypeName FROM stg.Lkp_AidType",
                    new[] { "AidTypeCode=AidTypeCode" }, new[] { "lkp_AidTypeName=AidTypeName:200" }, true);
                return Kit.MainOut(Kit.DerivedColumn(pipe, "DER - Labels and instrument", Kit.Out(l3, "Lookup Match Output"),
                    new Col("CategoryName", "REPLACENULL([lkp_CategoryName], \"Unknown category\")", DataType.DT_WSTR, 200),
                    new Col("FinanceTypeName", "REPLACENULL([lkp_FinanceTypeName], \"Unknown finance type\")", DataType.DT_WSTR, 200),
                    new Col("AidTypeName", "[AidTypeCode] == \"UNK\" ? \"Not reported\" : REPLACENULL([lkp_AidTypeName], \"Unknown aid type\")", DataType.DT_WSTR, 200),
                    new Col("FinancingInstrument", instrument, DataType.DT_WSTR, 30)));
            },
            "SELECT CategoryCode, FlowCode, FinanceTypeCode, AidTypeCode FROM dw.DimFlowType",
            new[] { "CategoryCode=CategoryCode", "FlowCode=FlowCode", "FinanceTypeCode=FinanceTypeCode", "AidTypeCode=AidTypeCode" });
    }

    public static Package DimChannel()
    {
        return Dimension("08_Load_DimChannel", "Channels of delivery (first implementing partner) grouped into the OECD channel categories.",
            "[dw].[DimChannel]",
            Latest("ChannelCode, ChannelName, ParentChannelCode", "ChannelCode"),
            (pipe, db, up) =>
            {
                // the first digit of a channel code gives its category (1xxxx public sector ... 9xxxx other)
                var d1 = Kit.DerivedColumn(pipe, "DER - Category digit", up,
                    new Col("CategoryDigit", "[ChannelCode] / 10000", DataType.DT_I4));
                var l = Kit.Lookup(pipe, db, "LKP - Channel category", Kit.MainOut(d1),
                    "SELECT ChannelCategoryCode / 10000 AS CategoryDigit, ChannelCategoryName FROM stg.Lkp_ChannelCategory",
                    new[] { "CategoryDigit=CategoryDigit" }, new[] { "lkp_ChannelCategoryName=ChannelCategoryName:100" }, true);
                return Kit.MainOut(Kit.DerivedColumn(pipe, "DER - Category name", Kit.Out(l, "Lookup Match Output"),
                    new Col("ChannelCategoryName", "REPLACENULL([lkp_ChannelCategoryName], \"Unspecified\")", DataType.DT_WSTR, 100)));
            },
            "SELECT ChannelCode FROM dw.DimChannel", new[] { "ChannelCode=ChannelCode" });
    }

    // =====================================================================================
    // 09_Load_Fact : stg.CRS_Clean -> dw.FactAidFlow with surrogate-key lookups
    // =====================================================================================
    public static Package Fact()
    {
        var p = Kit.NewPackage("09_Load_FactAidFlow", "Loads dw.FactAidFlow. Business codes are replaced by surrogate keys with Lookups; codes that are not found get the Unknown member (-1).");
        var db = Kit.AddDbConnection(p);
        Kit.AddIntVar(p, "RowsRead");
        Kit.AddIntVar(p, "RowsInserted");
        var truncate = Kit.AddSqlTask(p, db, "SQL - Empty fact table", "TRUNCATE TABLE dw.FactAidFlow;");

        string sql = "SELECT CleanRowID AS SourceCleanRowID, ReportingYear, CommitmentDate,\r\n" +
                     "       DonorCode, AgencyCode, RecipientCode, PurposeCode,\r\n" +
                     "       CategoryCode, FlowCode, FinanceTypeCode, AidTypeCode, ChannelCode,\r\n" +
                     "       CrsID, ProjectNumber, ProjectTitle,\r\n" +
                     "       USD_Commitment AS CommitmentUSDm, USD_Disbursement AS DisbursementUSDm, USD_Received AS ReceivedUSDm,\r\n" +
                     "       USD_Commitment_Defl AS CommitmentConstUSDm, USD_Disbursement_Defl AS DisbursementConstUSDm,\r\n" +
                     "       USD_GrantEquiv AS GrantEquivalentUSDm, IsCommitmentBlank, IsDisbursementBlank,\r\n" +
                     "       GenderMarker, EnvironmentMarker, ClimateMitigationMarker, ClimateAdaptationMarker,\r\n" +
                     "       BiodiversityMarker, DesertificationMarker, NutritionMarker, DisabilityMarker\r\n" +
                     "FROM stg.CRS_Clean;";
        TaskHost dft;
        var pipe = Kit.AddDataFlow(p, "DFT - Load FactAidFlow", out dft);
        var src = Kit.OleDbSource(pipe, db, "OLE_SRC - stg.CRS_Clean", sql);
        var cnt = Kit.RowCount(pipe, "CNT - Rows read", "RowsRead", Kit.MainOut(src));
        string cd = "(DT_DBTIMESTAMP)[CommitmentDate]";
        var keys = Kit.DerivedColumn(pipe, "DER - Date keys", Kit.MainOut(cnt),
            new Col("ReportingDateKey", "(DT_I4)[ReportingYear] * 10000 + 101", DataType.DT_I4),
            new Col("CommitmentDateValue", "ISNULL([CommitmentDate]) ? -1 : YEAR(" + cd + ") * 10000 + MONTH(" + cd + ") * 100 + DAY(" + cd + ")", DataType.DT_I4));

        var l0 = Kit.Lookup(pipe, db, "LKP - Commitment date", Kit.MainOut(keys), "SELECT DateKey FROM dw.DimDate",
            new[] { "CommitmentDateValue=DateKey" }, new[] { "lk_CommitmentDateKey=DateKey" }, true);
        var l1 = Kit.Lookup(pipe, db, "LKP - DonorKey", Kit.Out(l0, "Lookup Match Output"), "SELECT DonorKey, DonorCode, AgencyCode FROM dw.DimDonor",
            new[] { "DonorCode=DonorCode", "AgencyCode=AgencyCode" }, new[] { "lk_DonorKey=DonorKey" }, true);
        var l2 = Kit.Lookup(pipe, db, "LKP - RecipientKey", Kit.Out(l1, "Lookup Match Output"), "SELECT RecipientKey, RecipientCode FROM dw.DimRecipient",
            new[] { "RecipientCode=RecipientCode" }, new[] { "lk_RecipientKey=RecipientKey" }, true);
        var l3 = Kit.Lookup(pipe, db, "LKP - SectorKey", Kit.Out(l2, "Lookup Match Output"), "SELECT SectorKey, PurposeCode FROM dw.DimSector",
            new[] { "PurposeCode=PurposeCode" }, new[] { "lk_SectorKey=SectorKey" }, true);
        var l4 = Kit.Lookup(pipe, db, "LKP - FlowTypeKey", Kit.Out(l3, "Lookup Match Output"),
            "SELECT FlowTypeKey, CategoryCode, FlowCode, FinanceTypeCode, AidTypeCode FROM dw.DimFlowType",
            new[] { "CategoryCode=CategoryCode", "FlowCode=FlowCode", "FinanceTypeCode=FinanceTypeCode", "AidTypeCode=AidTypeCode" },
            new[] { "lk_FlowTypeKey=FlowTypeKey" }, true);
        var l5 = Kit.Lookup(pipe, db, "LKP - ChannelKey", Kit.Out(l4, "Lookup Match Output"), "SELECT ChannelKey, ChannelCode FROM dw.DimChannel",
            new[] { "ChannelCode=ChannelCode" }, new[] { "lk_ChannelKey=ChannelKey" }, true);
        var unknown = Kit.DerivedColumn(pipe, "DER - Unknown member (-1) when not found", Kit.Out(l5, "Lookup Match Output"),
            new Col("CommitmentDateKey", "REPLACENULL([lk_CommitmentDateKey], -1)", DataType.DT_I4),
            new Col("DonorKey", "REPLACENULL([lk_DonorKey], -1)", DataType.DT_I4),
            new Col("RecipientKey", "REPLACENULL([lk_RecipientKey], -1)", DataType.DT_I4),
            new Col("SectorKey", "REPLACENULL([lk_SectorKey], -1)", DataType.DT_I4),
            new Col("FlowTypeKey", "REPLACENULL([lk_FlowTypeKey], -1)", DataType.DT_I4),
            new Col("ChannelKey", "REPLACENULL([lk_ChannelKey], -1)", DataType.DT_I4));
        var cntIns = Kit.RowCount(pipe, "CNT - Rows inserted", "RowsInserted", Kit.MainOut(unknown));
        Kit.OleDbDest(pipe, db, "OLE_DST - dw.FactAidFlow", "[dw].[FactAidFlow]", Kit.MainOut(cntIns));

        var log = Kit.AddSqlTaskExpr(p, db, "SQL - Log row counts",
            Kit.LogExpr("09_Load_FactAidFlow", "\"Load dw.FactAidFlow\"", "dw.FactAidFlow",
                        "@[User::RowsRead]", "@[User::RowsInserted]", "0", "@[User::RowsRead] - @[User::RowsInserted]"));
        Kit.Then(p, truncate, dft);
        Kit.Then(p, dft, log);
        return p;
    }

    // =====================================================================================
    // 00_Master : runs everything in the right order
    // =====================================================================================
    public static Package Master()
    {
        var p = Kit.NewPackage("00_Master", "Runs the whole ETL: staging, lookups, cleaning, dimensions, fact. Safe to run again: every target is emptied first.");
        var db = Kit.AddDbConnection(p);
        Func<IDTSSequence, string, Executable> run = (parent, pkg) =>
        {
            var th = (TaskHost)parent.Executables.Add("Microsoft.ExecutePackageTask");
            th.Name = "EPT - " + pkg;
            th.Properties["UseProjectReference"].SetValue(th, true);
            th.Properties["PackageName"].SetValue(th, pkg + ".dtsx");
            return th;
        };
        var start = Kit.AddSqlTask(p, db, "SQL - Start run", "EXEC etl.usp_StartRun;");
        var e1 = run(p, "01_Load_Staging");
        var e2 = run(p, "02_Load_Lookups");
        var e3 = run(p, "03_Clean_Staging");
        var reset = Kit.AddSqlTask(p, db, "SQL - Empty fact and dimensions", "EXEC etl.usp_ResetWarehouse;");
        var seq = (Sequence)p.Executables.Add("STOCK:SEQUENCE");
        seq.Name = "SEQ - Load dimensions";
        foreach (var d in new[] { "04_Load_DimDonor", "05_Load_DimRecipient", "06_Load_DimSector", "07_Load_DimFlowType", "08_Load_DimChannel" })
            run(seq, d);
        var e9 = run(p, "09_Load_FactAidFlow");
        var end = Kit.AddSqlTask(p, db, "SQL - End run", "EXEC etl.usp_EndRun;");
        Kit.Then(p, start, e1); Kit.Then(p, e1, e2); Kit.Then(p, e2, e3); Kit.Then(p, e3, reset);
        Kit.Then(p, reset, seq); Kit.Then(p, seq, e9); Kit.Then(p, e9, end);
        return p;
    }
}
