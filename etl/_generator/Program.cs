// Builds the AidETL SSIS project (packages + Visual Studio solution) into etl/ssis.
// Usage: AidEtlGen.exe "<project root>" [packageNameFilter]
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using Microsoft.SqlServer.Dts.Runtime;

public static class Program
{
    public static int Main(string[] args)
    {
        string root = Path.GetFullPath(args[0]);
        Packages.DataRaw = Path.Combine(root, "data_raw");
        Packages.ProfilingCsv = Path.Combine(root, "etl", "profiling", "column_widths.csv");
        string outDir = Path.Combine(root, "etl", "ssis");
        string projDir = Path.Combine(outDir, "AidETL");
        Directory.CreateDirectory(projDir);

        var builders = new List<KeyValuePair<string, Func<Package>>> {
            new KeyValuePair<string, Func<Package>>("00_Master", Packages.Master),
            new KeyValuePair<string, Func<Package>>("01_Load_Staging", Packages.LoadStaging),
            new KeyValuePair<string, Func<Package>>("02_Load_Lookups", Packages.LoadLookups),
            new KeyValuePair<string, Func<Package>>("03_Clean_Staging", Packages.CleanStaging),
            new KeyValuePair<string, Func<Package>>("04_Load_DimDonor", Packages.DimDonor),
            new KeyValuePair<string, Func<Package>>("05_Load_DimRecipient", Packages.DimRecipient),
            new KeyValuePair<string, Func<Package>>("06_Load_DimSector", Packages.DimSector),
            new KeyValuePair<string, Func<Package>>("07_Load_DimFlowType", Packages.DimFlowType),
            new KeyValuePair<string, Func<Package>>("08_Load_DimChannel", Packages.DimChannel),
            new KeyValuePair<string, Func<Package>>("09_Load_FactAidFlow", Packages.Fact),
        };

        var packages = new List<Package>();
        foreach (var b in builders)
        {
            Console.WriteLine("Building " + b.Key);
            var p = b.Value();
            packages.Add(p);
        }

        // Pack everything as an SSIS project (.ispac), exactly like Visual Studio does on build.
        string ispac = Path.Combine(outDir, "AidETL.ispac");
        if (File.Exists(ispac)) File.Delete(ispac);
        using (var proj = Project.CreateProject(ispac))
        {
            proj.Name = "AidETL";
            proj.Description = "Following the Aid: ETL from the OECD CRS files into the AidDW warehouse";
            proj.ProtectionLevel = DTSProtectionLevel.DontSaveSensitive;
            var server = proj.Parameters.Add("ServerName", TypeCode.String);
            server.Value = "localhost";
            server.Description = "SQL Server instance that hosts AidDW";
            var folder = proj.Parameters.Add("DataRawFolder", TypeCode.String);
            folder.Value = Packages.DataRaw;
            folder.Description = "Folder with the CRS yearly text files and DAC-CRS-CODES.xlsx";
            foreach (var p in packages) proj.PackageItems.Add(p, p.Name + ".dtsx");
            proj.Save();
        }

        // Unpack the .ispac into a Visual Studio project folder.
        string manifest = null;
        using (var zip = ZipFile.OpenRead(ispac))
        {
            foreach (var e in zip.Entries)
            {
                if (e.FullName == "@Project.manifest")
                    using (var r = new StreamReader(e.Open())) manifest = r.ReadToEnd();
                else if (e.FullName.EndsWith(".dtsx") || e.FullName == "Project.params")
                    e.ExtractToFile(Path.Combine(projDir, e.FullName), true);
            }
        }
        WriteVsFiles(outDir, projDir, manifest);
        Console.WriteLine("Done: " + projDir);
        return 0;
    }

    static void WriteVsFiles(string outDir, string projDir, string manifest)
    {
        // the manifest is embedded in the .dtproj without its XML declaration
        int decl = manifest.IndexOf("?>");
        if (manifest.StartsWith("<?xml") && decl > 0) manifest = manifest.Substring(decl + 2).TrimStart();

        string dtproj =
"<?xml version=\"1.0\" encoding=\"utf-8\"?>\r\n" +
"<Project xmlns:xsd=\"http://www.w3.org/2001/XMLSchema\" xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\">\r\n" +
"  <ProductVersion>17.0.1000.7</ProductVersion>\r\n" +
"  <SchemaVersion>9.0.1.0</SchemaVersion>\r\n" +
"  <Database>\r\n    <Name>AidETL.database</Name>\r\n    <FullPath>AidETL.database</FullPath>\r\n  </Database>\r\n" +
"  <DataSources />\r\n  <DataSourceViews />\r\n" +
"  <DeploymentModel>Project</DeploymentModel>\r\n" +
"  <DeploymentModelSpecificContent>\r\n    <Manifest>\r\n" + manifest + "\r\n    </Manifest>\r\n  </DeploymentModelSpecificContent>\r\n" +
"  <ServerName />\r\n" +
"  <TargetServerVersion>SQLServer2025</TargetServerVersion>\r\n" +
"  <Configurations>\r\n    <Configuration>\r\n      <Name>Development</Name>\r\n      <Options>\r\n" +
"        <OutputPath>bin</OutputPath>\r\n        <ConnectionMappings />\r\n        <ConnectionProviderMappings />\r\n" +
"        <ConnectionSecurityMappings />\r\n        <DatabaseStorageLocations />\r\n" +
"        <TargetServerVersion>SQLServer2025</TargetServerVersion>\r\n        <ParameterConfigurationValues />\r\n" +
"      </Options>\r\n    </Configuration>\r\n  </Configurations>\r\n" +
"</Project>\r\n";
        File.WriteAllText(Path.Combine(projDir, "AidETL.dtproj"), dtproj, new UTF8Encoding(true));

        string database =
"<Database xmlns:xsd=\"http://www.w3.org/2001/XMLSchema\" xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" xmlns=\"http://schemas.microsoft.com/analysisservices/2003/engine\">\r\n" +
"  <ID>AidETL</ID>\r\n  <Name>AidETL</Name>\r\n" +
"  <CreatedTimestamp>0001-01-01T00:00:00Z</CreatedTimestamp>\r\n  <LastSchemaUpdate>0001-01-01T00:00:00Z</LastSchemaUpdate>\r\n" +
"  <LastProcessed>0001-01-01T00:00:00Z</LastProcessed>\r\n  <State>Unprocessed</State>\r\n" +
"  <LastUpdate>0001-01-01T00:00:00Z</LastUpdate>\r\n" +
"  <DataSourceImpersonationInfo>\r\n    <ImpersonationMode>Default</ImpersonationMode>\r\n    <ImpersonationInfoSecurity>Unchanged</ImpersonationInfoSecurity>\r\n  </DataSourceImpersonationInfo>\r\n" +
"</Database>\r\n";
        File.WriteAllText(Path.Combine(projDir, "AidETL.database"), database, new UTF8Encoding(true));

        string slnPath = Path.Combine(outDir, "AidETL.sln");
        string projGuid = "{B7C4E2A1-5D3F-4E8B-9A61-2F0C7D8E4A13}";
        if (!File.Exists(slnPath))
        {
            string sln =
"\r\nMicrosoft Visual Studio Solution File, Format Version 12.00\r\n" +
"# Visual Studio Version 17\r\n" +
"VisualStudioVersion = 17.14.0.0\r\n" +
"MinimumVisualStudioVersion = 10.0.40219.1\r\n" +
"Project(\"{159641D6-6404-4A2A-AE62-294DE0FE8301}\") = \"AidETL\", \"AidETL\\AidETL.dtproj\", \"" + projGuid + "\"\r\n" +
"EndProject\r\n" +
"Global\r\n" +
"\tGlobalSection(SolutionConfigurationPlatforms) = preSolution\r\n\t\tDevelopment|Default = Development|Default\r\n\tEndGlobalSection\r\n" +
"\tGlobalSection(ProjectConfigurationPlatforms) = postSolution\r\n" +
"\t\t" + projGuid + ".Development|Default.ActiveCfg = Development\r\n" +
"\t\t" + projGuid + ".Development|Default.Build.0 = Development\r\n" +
"\tEndGlobalSection\r\n" +
"\tGlobalSection(SolutionProperties) = preSolution\r\n\t\tHideSolutionNode = FALSE\r\n\tEndGlobalSection\r\n" +
"EndGlobal\r\n";
            File.WriteAllText(slnPath, sln, new UTF8Encoding(true));
        }
    }
}
