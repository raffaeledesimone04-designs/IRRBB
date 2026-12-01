"""Run the full pipeline: data -> rate simulation -> sensitivity -> metrics -> strategies -> figures.
Tables are written to results/, charts to figures/."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = ["01_data_check.py", "02_rate_simulation.py", "03_duration_dv01.py",
         "04_nii_eve.py", "05_capital_liquidity.py", "06_hedging_strategies.py",
         "07_figures.py"]

for step in STEPS:
    print(f"\n=== {step} ===")
    subprocess.run([sys.executable, str(ROOT / "scripts" / step)], check=True)
