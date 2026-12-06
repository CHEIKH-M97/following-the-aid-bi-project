"""
Pre-profiling of the raw OECD CRS yearly files (pipe-delimited, quoted, UTF-8).

Streams each file once and records, per year:
  - row count, malformed rows (wrong field count), exact duplicate rows, duplicate CrsID
  - blank rate per column
  - value distributions for the categorical columns that will become dimensions
  - numeric checks (non-numeric, negative, zero, sum) for the USD measures
  - date-format shapes for the date columns
  - the same key stats restricted to the MENA scope (Middle East + North of Sahara)

Usage:  python -I preprofile_crs.py <data_raw folder> <output json>
"""
import collections
import csv
import hashlib
import json
import os
import re
import sys
from multiprocessing import Pool

csv.field_size_limit(2**31 - 1)

CATEGORICAL = ["Year", "DonorName", "AgencyName", "RecipientName", "RegionName", "IncomegroupName",
               "FlowName", "Bi_Multi", "Category", "Finance_T", "Aid_T", "SectorName", "PurposeName",
               "ChannelName", "CurrencyCode", "Gender", "Environment", "ClimateMitigation",
               "ClimateAdaptation", "Biodiversity", "Desertification", "DIG", "RMNCH", "Nutrition",
               "Disability", "DRR", "Trade", "LDCflagName", "InitialReport", "SDGfocus"]
NUMERIC = ["USD_Commitment", "USD_Disbursement", "USD_Received", "USD_Commitment_Defl",
           "USD_Disbursement_Defl", "USD_GrantEquiv"]
DATES = ["CommitmentDate", "ExpectedStartDate", "CompletionDate"]
MENA_REGIONS = {"Middle East", "North of Sahara"}


def shape(v):
    """Turn a value into its format shape: 2021-03-05 -> 9999-99-99, 3/5/2021 -> 9/9/9999."""
    return re.sub(r"[A-Za-z]", "A", re.sub(r"\d", "9", v))[:25]


def num_stats():
    return {"blank": 0, "non_numeric": 0, "negative": 0, "zero": 0, "sum": 0.0, "min": None, "max": None}


def add_num(st, v):
    v = v.strip()
    if v == "":
        st["blank"] += 1
        return
    try:
        x = float(v)
    except ValueError:
        st["non_numeric"] += 1
        return
    st["sum"] += x
    if x < 0:
        st["negative"] += 1
    elif x == 0:
        st["zero"] += 1
    st["min"] = x if st["min"] is None else min(st["min"], x)
    st["max"] = x if st["max"] is None else max(st["max"], x)


def profile(path):
    year_file = os.path.basename(path)
    out = {"file": year_file, "rows": 0, "malformed": 0, "exact_duplicates": 0, "dup_crsid": 0}
    nul = {"lines": 0, "chars": 0}

    def strip_nul(lines):
        for line in lines:
            if "\x00" in line:
                nul["lines"] += 1
                nul["chars"] += line.count("\x00")
                line = line.replace("\x00", "")
            yield line

    with open(path, encoding="utf-8", errors="strict", newline="") as f:
        r = csv.reader(strip_nul(f), delimiter="|", quotechar='"')
        header = next(r)
        n_cols = len(header)
        idx = {c: i for i, c in enumerate(header)}
        blanks = collections.Counter()
        cats = {c: collections.Counter() for c in CATEGORICAL}
        nums = {c: num_stats() for c in NUMERIC}
        dates = {c: collections.Counter() for c in DATES}
        seen_rows, seen_crs = set(), set()
        whitespace_issues = collections.Counter()
        mena = {"rows": 0, "bi_multi_2": 0, "recipients": collections.Counter(), "donors": collections.Counter(),
                "flows": collections.Counter(), "nums": {c: num_stats() for c in NUMERIC},
                "sectors": collections.Counter()}
        tunisia = {"rows": 0, "nums": {c: num_stats() for c in NUMERIC}}
        bad_utf8 = 0

        for row in r:
            out["rows"] += 1
            if len(row) != n_cols:
                out["malformed"] += 1
                continue
            h = hashlib.blake2b("\x1f".join(row).encode("utf-8"), digest_size=12).digest()
            if h in seen_rows:
                out["exact_duplicates"] += 1
            else:
                seen_rows.add(h)
            crs = row[idx["CrsID"]]
            if crs:
                if crs in seen_crs:
                    out["dup_crsid"] += 1
                else:
                    seen_crs.add(crs)
            for c, i in idx.items():
                v = row[i]
                if v.strip() == "":
                    blanks[c] += 1
                elif v != v.strip():
                    whitespace_issues[c] += 1
            for c in CATEGORICAL:
                cats[c][row[idx[c]].strip()] += 1
            for c in NUMERIC:
                add_num(nums[c], row[idx[c]])
            for c in DATES:
                v = row[idx[c]].strip()
                dates[c][shape(v) if v else "<blank>"] += 1

            region = row[idx["RegionName"]].strip()
            if region in MENA_REGIONS:
                mena["rows"] += 1
                if row[idx["Bi_Multi"]].strip() == "2":
                    mena["bi_multi_2"] += 1
                mena["recipients"][row[idx["RecipientName"]].strip()] += 1
                mena["donors"][row[idx["DonorName"]].strip()] += 1
                mena["flows"][row[idx["FlowName"]].strip()] += 1
                mena["sectors"][row[idx["SectorName"]].strip()] += 1
                for c in NUMERIC:
                    add_num(mena["nums"][c], row[idx[c]])
            if row[idx["RecipientName"]].strip() == "Tunisia":
                tunisia["rows"] += 1
                for c in NUMERIC:
                    add_num(tunisia["nums"][c], row[idx[c]])

    out["nul_bytes"] = nul
    rows = out["rows"] or 1
    out["blank_rate"] = {c: round(blanks[c] / rows, 4) for c in header}
    out["leading_trailing_spaces"] = dict(whitespace_issues.most_common(15))
    out["categorical"] = {c: {"distinct": len(v), "top": v.most_common(12)} for c, v in cats.items()}
    out["numeric"] = nums
    out["date_shapes"] = {c: v.most_common(6) for c, v in dates.items()}
    mena["recipients"] = mena["recipients"].most_common()
    mena["donors_distinct"] = len(mena["donors"])
    mena["donors"] = mena["donors"].most_common(10)
    mena["flows"] = mena["flows"].most_common()
    mena["sectors"] = mena["sectors"].most_common(10)
    out["mena"] = mena
    out["tunisia"] = tunisia
    return out


if __name__ == "__main__":
    folder, out_json = sys.argv[1], sys.argv[2]
    files = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(" data.txt"))
    with Pool(min(6, len(files))) as pool:
        results = pool.map(profile, files)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, ensure_ascii=False)
    for res in results:
        print(f"{res['file']}: rows={res['rows']:,} malformed={res['malformed']} exact_dupes={res['exact_duplicates']:,} "
              f"NUL lines={res['nul_bytes']['lines']} MENA={res['mena']['rows']:,} Tunisia={res['tunisia']['rows']:,}")
