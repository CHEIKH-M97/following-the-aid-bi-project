"""Builds the submission ZIP with the folder structure required by the project description:
/data_raw /dw_design /etl /dashboard /report /presentation"""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "submission")
OUT = os.path.join(OUT_DIR, "Following_the_Aid_Cheikhrouhou_Douzi.zip")

FILES = {
    "data_raw": ["data_raw/README.md", "data_raw/DAC-CRS-CODES.xlsx", "data_raw/DAC-tables-CRS-codebook.xlsx"],
    "dw_design": ["dw_design/Star_Schema.pdf", "dw_design/Star_Schema.png", "dw_design/Data_Dictionary.xlsx",
                  "dw_design/Measure_Definitions.pdf"],
    "etl": ["etl/ETL_Report.pdf", "etl/backup/AidDW.bak"],
    "dashboard": ["dashboard/AidDashboard.pbix", "dashboard/AidDashboard_Report.pdf", "dashboard/DAX_Measures.pdf"],
    "report": ["report/Phase1_Use_Case_Proposal.pdf", "report/Phase4_Insights_Report.pdf"],
}
FOLDERS = {  # folder in the project -> folder in the zip, with files to skip
    "dw_design/sql": "dw_design/sql",
    "etl/ssis": "etl/ssis",
    "etl/profiling": "etl/profiling",
    "etl/screenshots": "etl/screenshots",
}
SKIP_DIRS = {"bin", "obj", ".vs"}
SKIP_FILES = {".gitkeep", "AidETL.ispac"}

os.makedirs(OUT_DIR, exist_ok=True)
added, total = 0, 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for target, files in FILES.items():
        for f in files:
            src = os.path.join(ROOT, f)
            arc = target + "/" + (f.split("/", 1)[1] if f.startswith(target + "/") else os.path.basename(f))
            if f.startswith("etl/backup/"):
                arc = "etl/backup/" + os.path.basename(f)
            z.write(src, arc)
            added += 1
            total += os.path.getsize(src)
    for folder, arcbase in FOLDERS.items():
        base = os.path.join(ROOT, folder)
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                if fn in SKIP_FILES or fn.startswith("_") or fn.endswith(".pyc"):
                    continue
                src = os.path.join(dirpath, fn)
                rel = os.path.relpath(src, base).replace(os.sep, "/")
                z.write(src, arcbase + "/" + rel)
                added += 1
                total += os.path.getsize(src)
    z.writestr("presentation/README.txt", "No oral presentation for this edition of the course (files submission only).\n")

print("written", OUT)
print("files:", added + 1, "| uncompressed MB:", round(total / 1e6, 1), "| zip MB:", round(os.path.getsize(OUT) / 1e6, 1))
