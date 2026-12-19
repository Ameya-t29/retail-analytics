"""Run the whole pipeline in order.

    python run_pipeline.py              # load data + all analyses
    python run_pipeline.py --skip-load  # reuse data already in the database
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("Load data", "etl/load_data.py"),
    ("Findings and charts", "models/eda_charts.py"),
    ("Forecasting", "models/forecast.py"),
    ("Segmentation", "models/segmentation.py"),
    ("Churn", "models/churn.py"),
]

skip_load = "--skip-load" in sys.argv
for name, script in STEPS:
    if skip_load and script.startswith("etl/"):
        continue
    print(f"\n===== {name} ({script}) =====", flush=True)
    if subprocess.run([sys.executable, script], cwd=ROOT).returncode != 0:
        sys.exit(f"Step failed: {script}")
print("\nPipeline finished.")