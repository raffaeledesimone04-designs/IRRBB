"""
Step 1 - Data: load First Republic's 31/12/2021 figures and check they reconcile.

1. reads the Excel files in data/ (balance sheet, income statement, deposits, capital);
2. checks that totals add up (assets = liabilities + equity, deposit lines, ...);
3. writes every input with its file, sheet and cell to results/01_data.md.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FIG, RES = ROOT / "figures", ROOT / "results"
FIG.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)

from data_loader import load, reconcile
from bank_model import base_balance_sheet, md_table

d = load()
print(f"Read {len(d.v)} values from {d.folder}\n")
checks = reconcile(d)
for c in checks:
    print("  OK -", c)

rows = [[k, f"{val:,.0f}" if abs(val) >= 10 else f"{val}", f, sheet, cell] for k, val, f, sheet, cell in d.source]
tab = md_table(["Item", "Value ($M)", "File", "Sheet", "Cell"], rows)
bs = base_balance_sheet()
summary = (f"Model balance sheet: assets {bs.total_assets:,.0f}, liabilities {bs.total_liabilities:,.0f}, "
           f"equity {bs.equity:,.0f}; uninsured deposits {bs.uninsured_share * 100:.1f}% of total; "
           f"CET1 {bs.cet1:,.0f}, Tier 1 {bs.tier1:,.0f}, RWA {bs.rwa:,.0f}.")
print("\n" + summary)
(RES / "01_data.md").write_text(
    "### Inputs read from data/ (31/12/2021 and Q4 2021, $ millions)\n\n" + tab +
    "\n\n### Reconciliation checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n\n" + summary + "\n",
    encoding="utf-8")
