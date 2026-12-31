"""Run the whole pipeline in the right order.

Run: python src/run_all.py
"""
import shutil
import subprocess
import sys

from config import ROOT

for script in ["generate_data", "data_quality", "build_model", "kpis", "early_warning",
               "root_cause", "reliability"]:
    print(f"\n=== {script} ===", flush=True)
    subprocess.run([sys.executable, ROOT / "src" / f"{script}.py"], check=True)

print("\n=== weibull.R ===", flush=True)
if shutil.which("Rscript"):
    subprocess.run(["Rscript", "r/weibull.R"], cwd=ROOT, check=True)
else:
    print("R is not installed, this step is skipped.")
