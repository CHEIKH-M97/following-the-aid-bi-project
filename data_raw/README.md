# Raw data

| File | Source | In this folder |
|---|---|---|
| `CRS 2019 data.txt` ... `CRS 2024 data.txt` | OECD Creditor Reporting System, yearly bulk files (pipe-delimited, UTF-8, 102 columns, 2,151,930 rows in total, 2.3 GB) | No (too large), see below |
| `DAC-CRS-CODES.xlsx` | OECD DAC and CRS code lists (May 2026) | Yes |
| `DAC-tables-CRS-codebook.xlsx` | OECD CRS codebook: description of every column (Aug 2025) | Yes |

## Getting the six CRS files

Download each zip from the OECD file server and unzip it into this folder:

```
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2019 data.zip
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2020 data.zip
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2021 data.zip
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2022 data.zip
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2023 data.zip
https://webfs-dcd.oecd.org/files/dotStat/DSD_CRS/CRS 2024 data.zip
```

The files we used were downloaded on 6 December 2026 (OECD release of October 2026). Row counts per file
(used to check the SSIS load): 2019: 300,790 | 2020: 314,603 | 2021: 399,867 | 2022: 373,060 | 2023: 393,362 | 2024: 370,248.
