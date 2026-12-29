# Following the Aid

Data warehouse and BI project, 2026/27: development aid to Tunisia and the MENA region, 2019-2024.
Group: Yessin Cheikhrouhou, Nour Douzi.

From the OECD Creditor Reporting System (CRS) files to a SQL Server star schema (SSIS ETL) and a Power BI report.

## Deliverables

| Phase | Deliverable | File |
|---|---|---|
| 1 | Use case proposal | `report/Phase1_Use_Case_Proposal.pdf` |
| 2 | Star schema diagram | `dw_design/Star_Schema.pdf` (and `.png`) |
| 2 | SQL script that creates the warehouse | `dw_design/sql/AidDW_create_all.sql` (scripts 01-06 separately) |
| 2 | Data dictionary | `dw_design/Data_Dictionary.xlsx` |
| 2 | Measure definitions | `dw_design/Measure_Definitions.pdf` |
| 2 | SSIS solution | `etl/ssis/AidETL.sln` (10 packages, run `00_Master.dtsx`) |
| 2 | Database backup | `etl/backup/AidDW.bak` (ZIP only, not on GitHub) |
| 2 | ETL report | `etl/ETL_Report.pdf` |
| 3 | Power BI report | `dashboard/AidDashboard.pbix` |
| 3 | PDF export of the report | `dashboard/AidDashboard_Report.pdf` |
| 3 | DAX measures list | `dashboard/DAX_Measures.pdf` |
| 4 | Insights report | `report/Phase4_Insights_Report.pdf` |

## Data

* `data_raw/CRS 2019 data.txt` ... `CRS 2024 data.txt`: OECD CRS yearly bulk files (pipe-delimited, UTF-8, 102 columns, 2.15 million rows).
  They are too large for GitHub. Download them from the OECD (`https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2024 data.zip`, same pattern for each year) and unzip them in `data_raw/`.
* `data_raw/DAC-CRS-CODES.xlsx`: OECD code lists (second source, read by SSIS).
* `data_raw/DAC-tables-CRS-codebook.xlsx`: description of the CRS columns (used for the data dictionary).


## Folder structure

| Folder | Contents |
|---|---|
| `data_raw/` | Original source files |
| `dw_design/` | Star schema, SQL scripts, data dictionary, measure definitions |
| `etl/` | SSIS solution, profiling queries, screenshots, backup, ETL report |
| `dashboard/` | Power BI report (.pbix), PDF export, DAX measures list |
| `report/` | Phase 1 proposal and Phase 4 insights report |

## Tools

SQL Server 2025 Developer, SSMS 21, Visual Studio 2022 with SQL Server Integration Services Projects, Power BI Desktop.
