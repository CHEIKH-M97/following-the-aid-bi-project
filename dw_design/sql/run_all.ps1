# Runs the warehouse creation scripts (01..06) in order against a SQL Server instance.
# Usage (PowerShell):  .\run_all.ps1                 # localhost, Windows authentication
#                      .\run_all.ps1 -Server "PC\SQLEXPRESS"
# Each script is split on lines containing only GO, like SSMS does.
param([string]$Server = "localhost")

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$scripts = Get-ChildItem -Path $here -Filter "0*.sql" | Sort-Object Name

$conn = New-Object System.Data.SqlClient.SqlConnection "Server=$Server;Database=master;Integrated Security=True;TrustServerCertificate=True"
$conn.Open()
$conn.add_InfoMessage({ param($s, $e) Write-Host "    [info] $($e.Message)" })
try {
    foreach ($file in $scripts) {
        Write-Host "==> $($file.Name)"
        $text = [System.IO.File]::ReadAllText($file.FullName, [System.Text.Encoding]::UTF8)
        $batches = [regex]::Split($text, '(?im)^\s*GO\s*$') | Where-Object { $_.Trim() -ne "" }
        foreach ($batch in $batches) {
            $cmd = $conn.CreateCommand()
            $cmd.CommandText = $batch
            $cmd.CommandTimeout = 600
            $reader = $cmd.ExecuteReader()
            do {
                if ($reader.FieldCount -gt 0) {
                    while ($reader.Read()) {
                        $vals = for ($i = 0; $i -lt $reader.FieldCount; $i++) { "$($reader.GetName($i))=$($reader.GetValue($i))" }
                        Write-Host "    $($vals -join ', ')"
                    }
                }
            } while ($reader.NextResult())
            $reader.Close()
        }
    }
    Write-Host "All scripts completed."
}
finally {
    $conn.Close()
}
