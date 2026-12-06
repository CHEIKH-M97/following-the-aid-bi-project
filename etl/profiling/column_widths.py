"""
Measures, for every column of the raw CRS files: max text length, whether values are
numeric / integer / date, max decimals, and an example value. Used to size the staging
tables and the SSIS Flat File connection (whose default width of 50 would truncate).

Usage:  python -I column_widths.py <data_raw folder> <output csv>
"""
import csv
import os
import re
import sys
from multiprocessing import Pool

csv.field_size_limit(2**31 - 1)
INT_RE = re.compile(r"^-?\d+$")
NUM_RE = re.compile(r"^-?\d*\.?\d+(?:[eE][-+]?\d+)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?$")


def scan(path):
    stats = {}
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader((l.replace("\x00", "") for l in f), delimiter="|", quotechar='"')
        header = next(r)
        for c in header:
            stats[c] = {"max_len": 0, "non_blank": 0, "int": 0, "num": 0, "date": 0, "max_dec": 0,
                        "max_int_digits": 0, "example": ""}
        for row in r:
            if len(row) != len(header):
                continue
            for c, v in zip(header, row):
                s = stats[c]
                v = v.strip()
                if not v:
                    continue
                s["non_blank"] += 1
                if len(v) > s["max_len"]:
                    s["max_len"] = len(v)
                    s["example"] = v[:60]
                if INT_RE.match(v):
                    s["int"] += 1
                    s["num"] += 1
                    s["max_int_digits"] = max(s["max_int_digits"], len(v.lstrip("-")))
                elif NUM_RE.match(v):
                    s["num"] += 1
                    if "." in v and "e" not in v.lower():
                        whole, dec = v.lstrip("-").split(".")
                        s["max_dec"] = max(s["max_dec"], len(dec))
                        s["max_int_digits"] = max(s["max_int_digits"], len(whole))
                elif DATE_RE.match(v):
                    s["date"] += 1
    return header, stats


def merge(results):
    header = results[0][0]
    total = {c: {"max_len": 0, "non_blank": 0, "int": 0, "num": 0, "date": 0, "max_dec": 0,
                 "max_int_digits": 0, "example": ""} for c in header}
    for _, st in results:
        for c in header:
            a, b = total[c], st[c]
            if b["max_len"] > a["max_len"]:
                a["max_len"], a["example"] = b["max_len"], b["example"]
            for k in ("non_blank", "int", "num", "date"):
                a[k] += b[k]
            a["max_dec"] = max(a["max_dec"], b["max_dec"])
            a["max_int_digits"] = max(a["max_int_digits"], b["max_int_digits"])
    return header, total


def infer(s):
    nb = s["non_blank"]
    if nb == 0:
        return "empty"
    if s["date"] == nb:
        return "date"
    if s["int"] == nb:
        return "int"
    if s["num"] == nb:
        return "decimal"
    return "text"


if __name__ == "__main__":
    folder, out_csv = sys.argv[1], sys.argv[2]
    files = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(" data.txt"))
    with Pool(len(files)) as pool:
        header, total = merge(pool.map(scan, files))
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ordinal", "column", "inferred_type", "max_len", "max_int_digits", "max_decimals",
                    "non_blank", "example_longest"])
        for i, c in enumerate(header, 1):
            s = total[c]
            w.writerow([i, c, infer(s), s["max_len"], s["max_int_digits"], s["max_dec"], s["non_blank"], s["example"]])
    print("written", out_csv)
