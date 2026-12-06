@echo off
rem Compiles the SSIS package generator (needs the SSIS 17.0 assemblies from SQL Server 2025 / SSIS Projects extension)
set GAC=C:\Windows\Microsoft.NET\assembly
set CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe
"%CSC%" -nologo -platform:x64 -out:"%~dp0AidEtlGen.exe" ^
 -r:"%GAC%\GAC_MSIL\Microsoft.SqlServer.ManagedDTS\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SqlServer.ManagedDTS.dll" ^
 -r:"%GAC%\GAC_MSIL\Microsoft.SqlServer.DTSPipelineWrap\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SqlServer.DTSPipelineWrap.dll" ^
 -r:"%GAC%\GAC_64\Microsoft.SqlServer.DTSRuntimeWrap\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SqlServer.DTSRuntimeWrap.dll" ^
 -r:System.IO.Compression.dll -r:System.IO.Compression.FileSystem.dll -r:System.Data.dll -r:System.Core.dll ^
 "%~dp0SsisKit.cs" "%~dp0Packages.cs" "%~dp0Program.cs"
