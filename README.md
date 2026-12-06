# Data Warehouse & BI Project (2026/27)

End-to-end BI solution: raw data → SQL Server data warehouse (star schema) → SSIS ETL → Power BI dashboards → insights.

> **Use case:** *Following the Aid*: development finance to Tunisia and the MENA region, 2019–2024
> **Dataset:** OECD DAC Creditor Reporting System (CRS) yearly bulk files 2019–2024 (`data_raw/`, not committed: 2.3 GB)
> **Group members:** Yessin Cheikhrouhou, Nour Douzi

## Repository structure

| Folder | Contents |
|---|---|
| `data_raw/` | Original, untouched source files |
| `dw_design/` | Star schema diagram, data dictionary, measure definitions |
| `dw_design/sql/` | T-SQL scripts that create the warehouse (staging, dimensions, fact, keys) |
| `etl/ssis/` | SSIS solution (`.sln`, `.dtproj`, `.dtsx` packages) |
| `etl/profiling/` | Data-profiling queries and results |
| `etl/backup/` | Database backup (`.bak`), not committed to git (size) |
| `etl/` | ETL report (control/data flow screenshots, cleaning rules, row-count reconciliation) |
| `dashboard/` | Power BI `.pbix`, PDF export, DAX measures list |
| `report/` | Phase 1 proposal and Phase 4 insights report |
| `presentation/` | Final slides |

## Deadlines

| Phase | Deliverable | Due |
|---|---|---|
| 1 | Use case proposal | Dec 5 |
| 2 | DW design + ETL (SSMS / SSIS) | Dec 12 |
| 3 | Power BI dashboards + DAX | Dec 28 |
| 4 | Insights report | Dec 28 |
| — | ZIP on UVT Platform + GitHub link | Dec 28 |
| — | Oral presentation (10 min + 5 min Q&A) | week of Dec 30 |

## Tooling

- SQL Server 2022 Developer (default instance `localhost`)
- SQL Server Management Studio
- Visual Studio 2022 Community + *SQL Server Integration Services Projects* extension
- Power BI Desktop
- VS Code (editing SQL / docs)

## How to rebuild

1. Run the scripts in `dw_design/sql/` in order to create the `DW` database.
2. Open `etl/ssis/*.sln` in Visual Studio and run the master package (staging → dimensions → fact).
3. Open `dashboard/*.pbix` and refresh against `localhost`.
