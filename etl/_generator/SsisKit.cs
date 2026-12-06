// Helper layer over the SSIS object model (Microsoft.SqlServer.ManagedDTS / DTSPipelineWrap, v17 = SQL Server 2025).
// Written for the .NET Framework 4 compiler (C# 5): no string interpolation, no nameof.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Microsoft.SqlServer.Dts.Runtime;
using Microsoft.SqlServer.Dts.Pipeline.Wrapper;
using RT = Microsoft.SqlServer.Dts.Runtime.Wrapper;
using DataType = Microsoft.SqlServer.Dts.Runtime.Wrapper.DataType;

public class Col
{
    public string Name, Expr; public DataType Type; public int Len, Prec, Scale;
    public bool Redirect;
    public Col(string name, string expr, DataType type, int len = 0, int prec = 0, int scale = 0, bool redirect = false)
    { Name = name; Expr = expr; Type = type; Len = len; Prec = prec; Scale = scale; Redirect = redirect; }
}

public static class Kit
{
    public static Application App = new Application();
    public const string DbCmName = "AidDW";

    // SSIS object names cannot contain characters such as . : = ? [ ] / and backslash
    public static string Safe(string n) { return n.Replace(".", "_").Replace("?", "").Replace(":", "").Replace("=", "-").Replace("[", "(").Replace("]", ")").Replace("/", "-").Replace("\\", "-"); }

    // ------------------------------------------------------------------ package level
    public static Package NewPackage(string name, string description)
    {
        var p = new Package();
        p.Name = name;
        p.Description = description;
        p.ProtectionLevel = DTSProtectionLevel.DontSaveSensitive;
        return p;
    }

    public static ConnectionManager AddDbConnection(Package p)
    {
        var cm = p.Connections.Add("OLEDB");
        cm.Name = DbCmName;
        cm.Description = "AidDW data warehouse (SQL Server)";
        cm.ConnectionString = "Data Source=localhost;Initial Catalog=AidDW;Provider=MSOLEDBSQL19;Integrated Security=SSPI;Use Encryption for Data=Optional;Application Name=AidETL;";
        cm.SetExpression("ServerName", "@[$Project::ServerName]");
        return cm;
    }

    public static Variable AddIntVar(Package p, string name)
    {
        return p.Variables.Add(name, false, "User", 0);
    }

    public static TaskHost AddSqlTask(IDTSSequence parent, ConnectionManager cm, string name, string sql)
    {
        var th = (TaskHost)parent.Executables.Add("STOCK:SQLTask");
        th.Name = Safe(name);
        th.Properties["Connection"].SetValue(th, cm.ID);
        th.Properties["SqlStatementSource"].SetValue(th, sql);
        return th;
    }

    public static TaskHost AddSqlTaskExpr(IDTSSequence parent, ConnectionManager cm, string name, string sqlExpression)
    {
        var th = AddSqlTask(parent, cm, name, "-- built by expression");
        th.SetExpression("SqlStatementSource", sqlExpression);
        return th;
    }

    public static MainPipe AddDataFlow(IDTSSequence parent, string name, out TaskHost host)
    {
        host = (TaskHost)parent.Executables.Add("STOCK:PipelineTask");
        host.Name = Safe(name);
        host.Properties["DefaultBufferMaxRows"].SetValue(host, 10000);
        host.Properties["AutoAdjustBufferSize"].SetValue(host, true);
        return (MainPipe)host.InnerObject;
    }

    public static void Then(IDTSSequence parent, Executable a, Executable b)
    {
        parent.PrecedenceConstraints.Add(a, b);
    }

    // "EXEC etl.usp_LogStep ..." built from variables at run time
    public static string LogExpr(string package, string stepExpr, string table, string readExpr, string insertedExpr,
                                 string rejectedExpr, string filteredExpr)
    {
        return "\"EXEC etl.usp_LogStep @PackageName = N'" + package + "', @StepName = N'\" + " + stepExpr +
               " + \"', @TargetTable = N'" + table + "', @RowsRead = \" + (DT_WSTR,12)(" + readExpr +
               ") + \", @RowsInserted = \" + (DT_WSTR,12)(" + insertedExpr +
               ") + \", @RowsRejected = \" + (DT_WSTR,12)(" + rejectedExpr +
               ") + \", @RowsFilteredOut = \" + (DT_WSTR,12)(" + filteredExpr + ")";
    }

    // ------------------------------------------------------------------ pipeline helpers
    public static IDTSComponentMetaData100 NewComponent(MainPipe pipe, string classId, string name, out CManagedComponentWrapper inst)
    {
        var c = pipe.ComponentMetaDataCollection.New();
        c.ComponentClassID = classId;
        inst = c.Instantiate();
        inst.ProvideComponentProperties();
        c.Name = Safe(name);
        return c;
    }

    static void UseConnection(IDTSComponentMetaData100 c, ConnectionManager cm)
    {
        c.RuntimeConnectionCollection[0].ConnectionManager = DtsConvert.GetExtendedInterface(cm);
        c.RuntimeConnectionCollection[0].ConnectionManagerID = cm.ID;
    }

    static void Refresh(CManagedComponentWrapper inst)
    {
        inst.AcquireConnections(null);
        inst.ReinitializeMetaData();
        inst.ReleaseConnections();
    }

    public static void Link(MainPipe pipe, IDTSOutput100 from, IDTSComponentMetaData100 to)
    {
        var path = pipe.PathCollection.New();
        path.AttachPathAndPropagateNotifications(from, to.InputCollection[0]);
    }

    public static IDTSOutput100 Out(IDTSComponentMetaData100 c, string nameContains)
    {
        foreach (IDTSOutput100 o in c.OutputCollection)
            if (o.Name.IndexOf(nameContains, StringComparison.OrdinalIgnoreCase) >= 0) return o;
        throw new Exception("Output '" + nameContains + "' not found on " + c.Name);
    }

    public static IDTSOutput100 MainOut(IDTSComponentMetaData100 c)
    {
        foreach (IDTSOutput100 o in c.OutputCollection) if (!o.IsErrorOut) return o;
        throw new Exception("No main output on " + c.Name);
    }

    public static IDTSOutput100 ErrorOut(IDTSComponentMetaData100 c)
    {
        foreach (IDTSOutput100 o in c.OutputCollection) if (o.IsErrorOut) return o;
        throw new Exception("No error output on " + c.Name);
    }

    // Select (read-only) only the input columns that the expressions mention.
    static void SelectReferenced(IDTSComponentMetaData100 c, CManagedComponentWrapper inst, IEnumerable<string> expressions)
    {
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var e in expressions)
            foreach (Match m in Regex.Matches(e, @"(?<!@)\[([^\]\[]+)\]")) names.Add(m.Groups[1].Value);
        var input = c.InputCollection[0];
        var vin = input.GetVirtualInput();
        foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection)
            if (names.Contains(vc.Name)) inst.SetUsageType(input.ID, vin, vc.LineageID, DTSUsageType.UT_READONLY);
    }

    // Turn [Column Name] references into #lineageID, which is how SSIS stores expressions.
    static string ToLineage(IDTSComponentMetaData100 c, string friendly)
    {
        var input = c.InputCollection[0];
        var map = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        foreach (IDTSInputColumn100 ic in input.InputColumnCollection) map[ic.Name] = ic.LineageID;
        return Regex.Replace(friendly, @"(?<!@)\[([^\]\[]+)\]", m =>
        {
            int id;
            if (map.TryGetValue(m.Groups[1].Value, out id)) return "#" + id;
            if (m.Groups[1].Value.StartsWith("User::") || m.Groups[1].Value.StartsWith("$")) return m.Value;
            throw new Exception("Expression in '" + c.Name + "' references unknown column [" + m.Groups[1].Value + "]");
        });
    }

    // ------------------------------------------------------------------ sources
    public static IDTSComponentMetaData100 OleDbSource(MainPipe pipe, ConnectionManager cm, string name, string sql)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.OLEDBSource", name, out inst);
        UseConnection(c, cm);
        inst.SetComponentProperty("AccessMode", 2);
        inst.SetComponentProperty("SqlCommand", sql);
        Refresh(inst);
        return c;
    }

    public static IDTSComponentMetaData100 ExcelSource(MainPipe pipe, ConnectionManager cm, string name, string sql)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.ExcelSource", name, out inst);
        UseConnection(c, cm);
        inst.SetComponentProperty("AccessMode", 2);
        inst.SetComponentProperty("SqlCommand", sql);
        Refresh(inst);
        return c;
    }

    public static IDTSComponentMetaData100 FlatFileSource(MainPipe pipe, ConnectionManager cm, string name)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.FlatFileSource", name, out inst);
        UseConnection(c, cm);
        inst.SetComponentProperty("RetainNulls", false);
        Refresh(inst);
        foreach (IDTSOutputColumn100 oc in MainOut(c).OutputColumnCollection)
        {
            oc.ErrorRowDisposition = DTSRowDisposition.RD_RedirectRow;
            oc.TruncationRowDisposition = DTSRowDisposition.RD_RedirectRow;
        }
        return c;
    }

    // ------------------------------------------------------------------ destination (maps columns by name)
    public static IDTSComponentMetaData100 OleDbDest(MainPipe pipe, ConnectionManager cm, string name, string table,
                                                     IDTSOutput100 upstream, bool keepNulls = false)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.OLEDBDestination", name, out inst);
        UseConnection(c, cm);
        inst.SetComponentProperty("AccessMode", 3);
        inst.SetComponentProperty("OpenRowset", table);
        inst.SetComponentProperty("FastLoadKeepNulls", keepNulls);
        inst.SetComponentProperty("FastLoadOptions", "TABLOCK,CHECK_CONSTRAINTS");
        Refresh(inst);
        Link(pipe, upstream, c);
        var input = c.InputCollection[0];
        var vin = input.GetVirtualInput();
        var ext = new Dictionary<string, IDTSExternalMetadataColumn100>(StringComparer.OrdinalIgnoreCase);
        foreach (IDTSExternalMetadataColumn100 e in input.ExternalMetadataColumnCollection) ext[e.Name] = e;
        int mapped = 0;
        foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection)
        {
            IDTSExternalMetadataColumn100 e;
            if (!ext.TryGetValue(vc.Name, out e)) continue;
            var ic = inst.SetUsageType(input.ID, vin, vc.LineageID, DTSUsageType.UT_READONLY);
            inst.MapInputColumn(input.ID, ic.ID, e.ID);
            mapped++;
        }
        Console.WriteLine("      " + name + ": mapped " + mapped + " columns into " + table);
        return c;
    }

    // ------------------------------------------------------------------ transformations
    public static IDTSComponentMetaData100 RowCount(MainPipe pipe, string name, string variable, IDTSOutput100 upstream)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.RowCount", name, out inst);
        inst.SetComponentProperty("VariableName", "User::" + variable);
        Link(pipe, upstream, c);
        return c;
    }

    public static IDTSComponentMetaData100 DerivedColumn(MainPipe pipe, string name, IDTSOutput100 upstream, params Col[] cols)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.DerivedColumn", name, out inst);
        Link(pipe, upstream, c);
        SelectReferenced(c, inst, cols.Select(x => x.Expr));
        var output = MainOut(c);
        foreach (var col in cols)
        {
            var oc = inst.InsertOutputColumnAt(output.ID, output.OutputColumnCollection.Count, col.Name, "");
            oc.SetDataTypeProperties(col.Type, col.Len, col.Prec, col.Scale, 0);
            oc.ExternalMetadataColumnID = 0;
            var disp = col.Redirect ? DTSRowDisposition.RD_RedirectRow : DTSRowDisposition.RD_FailComponent;
            oc.ErrorRowDisposition = disp;
            oc.TruncationRowDisposition = disp;
            oc.ErrorOrTruncationOperation = "Computation";
            inst.SetOutputColumnProperty(output.ID, oc.ID, "Expression", ToLineage(c, col.Expr));
            inst.SetOutputColumnProperty(output.ID, oc.ID, "FriendlyExpression", col.Expr);
        }
        return c;
    }

    public static IDTSComponentMetaData100 DataConvert(MainPipe pipe, string name, IDTSOutput100 upstream,
                                                       Func<IDTSVirtualInputColumn100, Col> rule)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.DataConvert", name, out inst);
        Link(pipe, upstream, c);
        var input = c.InputCollection[0];
        var vin = input.GetVirtualInput();
        var output = MainOut(c);
        foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection)
        {
            var target = rule(vc);
            if (target == null) continue;
            inst.SetUsageType(input.ID, vin, vc.LineageID, DTSUsageType.UT_READONLY);
            var oc = inst.InsertOutputColumnAt(output.ID, output.OutputColumnCollection.Count, target.Name, "");
            inst.SetOutputColumnDataTypeProperties(output.ID, oc.ID, target.Type, target.Len, target.Prec, target.Scale, 0);
            inst.SetOutputColumnProperty(output.ID, oc.ID, "SourceInputColumnLineageID", vc.LineageID);
            oc.ErrorRowDisposition = DTSRowDisposition.RD_FailComponent;
            oc.TruncationRowDisposition = DTSRowDisposition.RD_FailComponent;
        }
        return c;
    }

    // outputs: (name, expression) in evaluation order; the default output keeps the remaining rows
    public static IDTSComponentMetaData100 ConditionalSplit(MainPipe pipe, string name, IDTSOutput100 upstream,
                                                            string defaultName, params string[] nameExprPairs)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.ConditionalSplit", name, out inst);
        Link(pipe, upstream, c);
        SelectReferenced(c, inst, nameExprPairs.Where((x, i) => i % 2 == 1));
        var def = MainOut(c);
        def.Name = Safe(defaultName);
        for (int i = 0; i < nameExprPairs.Length; i += 2)
        {
            var o = inst.InsertOutput(DTSInsertPlacement.IP_BEFORE, def.ID);
            o.Name = Safe(nameExprPairs[i]);
            o.IsErrorOut = false;
            inst.SetOutputProperty(o.ID, "Expression", ToLineage(c, nameExprPairs[i + 1]));
            inst.SetOutputProperty(o.ID, "FriendlyExpression", nameExprPairs[i + 1]);
            inst.SetOutputProperty(o.ID, "EvaluationOrder", i / 2);
        }
        return c;
    }

    // joins: inputColumn=referenceColumn ; outputs: newName=referenceColumn ; ignoreNoMatch -> NULLs instead of a no-match output
    public static IDTSComponentMetaData100 Lookup(MainPipe pipe, ConnectionManager cm, string name, IDTSOutput100 upstream,
                                                  string sql, string[] joins, string[] outputs, bool ignoreNoMatch)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.Lookup", name, out inst);
        UseConnection(c, cm);
        inst.SetComponentProperty("SqlCommand", sql);
        inst.SetComponentProperty("CacheType", 0);                       // full cache
        inst.SetComponentProperty("NoMatchBehavior", ignoreNoMatch ? 0 : 1);
        Link(pipe, upstream, c);
        Refresh(inst);
        var input = c.InputCollection[0];
        var vin = input.GetVirtualInput();
        foreach (var j in joins)
        {
            var parts = j.Split('=');
            var vc = vin.VirtualInputColumnCollection.Cast<IDTSVirtualInputColumn100>().First(v => v.Name == parts[0]);
            var ic = inst.SetUsageType(input.ID, vin, vc.LineageID, DTSUsageType.UT_READONLY);
            inst.SetInputColumnProperty(input.ID, ic.ID, "JoinToReferenceColumn", parts[1]);
        }
        var match = Out(c, "Lookup Match Output");
        foreach (var o in outputs)
        {
            // "newName=referenceColumn" (INT key) or "newName=referenceColumn:length" (NVARCHAR)
            var parts = o.Split('=');
            var refParts = parts[1].Split(':');
            var oc = inst.InsertOutputColumnAt(match.ID, match.OutputColumnCollection.Count, parts[0], "");
            if (refParts.Length > 1) oc.SetDataTypeProperties(DataType.DT_WSTR, int.Parse(refParts[1]), 0, 0, 0);
            else oc.SetDataTypeProperties(DataType.DT_I4, 0, 0, 0, 0);
            inst.SetOutputColumnProperty(match.ID, oc.ID, "CopyFromReferenceColumn", refParts[0]);
        }
        if (ignoreNoMatch) match.ErrorRowDisposition = DTSRowDisposition.RD_IgnoreFailure;
        return c;
    }

    public static IDTSComponentMetaData100 SortDistinct(MainPipe pipe, string name, IDTSOutput100 upstream, IEnumerable<string> keep)
    {
        CManagedComponentWrapper inst;
        var c = NewComponent(pipe, "Microsoft.Sort", name, out inst);
        inst.SetComponentProperty("EliminateDuplicates", true);
        Link(pipe, upstream, c);
        var input = c.InputCollection[0];
        var vin = input.GetVirtualInput();
        var wanted = new HashSet<string>(keep, StringComparer.OrdinalIgnoreCase);
        int pos = 1;
        foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection)
        {
            if (!wanted.Contains(vc.Name)) continue;
            var ic = inst.SetUsageType(input.ID, vin, vc.LineageID, DTSUsageType.UT_READONLY);
            inst.SetInputColumnProperty(input.ID, ic.ID, "NewSortKeyPosition", pos++);
        }
        return c;
    }
}
