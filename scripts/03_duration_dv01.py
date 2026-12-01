"""
Step 3 - Balance sheet sensitivity: duration gap and DV01.

DV01 is the balance sheet's "Delta": bump rates by +/-1 bp and revalue equity.
    DV01 = (EVE(+1bp) - EVE(-1bp)) / 2
Duration gap = asset duration - liability duration.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FIG, RES = ROOT / "figures", ROOT / "results"
FIG.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)

import matplotlib.pyplot as plt
import numpy as np

from bank_model import base_balance_sheet, dv01, md_table

bs = base_balance_sheet()
dA = sum(x["amount"] * x["D"] for x in bs.assets) / bs.total_assets
dL = sum(x["amount"] * x["D"] for x in bs.liabilities) / bs.total_liabilities

tab_a = md_table(["Asset", "$M", "Rate type", "Duration (y)"],
                 [[x["name"], f"{x['amount']:,.0f}", x["type"], x["D"]] for x in bs.assets])
tab_l = md_table(["Liability", "$M", "Rate type", "Duration (y)"],
                 [[x["name"], f"{x['amount']:,.0f}", x["type"], x["D"]] for x in bs.liabilities])
summary = (f"Total assets {bs.total_assets:,.0f} | total liabilities {bs.total_liabilities:,.0f} | "
           f"equity {bs.equity:,.0f}\n"
           f"Asset duration {dA:.2f}y | liability duration {dL:.2f}y | duration gap {dA - dL:.2f}y\n"
           f"Average fixed-rate yield (calibrated on Q4 2021 interest income): {bs.y_fix * 100:.2f}%\n"
           f"DV01: {dv01(bs):,.1f} $M per +1 bp -> +100 bp = {dv01(bs) * 100:,.0f} $M")
print(tab_a, "\n\n", tab_l, "\n\n", summary)
(RES / "03_duration_dv01.md").write_text(
    "### Balance sheet at 31/12/2021 ($ millions) and duration assumptions\n\n" + tab_a + "\n\n" + tab_l +
    "\n\n```\n" + summary + "\n```\n", encoding="utf-8")

# Figure: contribution of each line to DV01
h = 0.0001
names = [x["name"] for x in bs.assets] + [y["name"] for y in bs.liabilities]
vals = [-x["amount"] * x["D"] * h for x in bs.assets] + [y["amount"] * y["D"] * h for y in bs.liabilities]
order = np.argsort(vals)
fig, ax = plt.subplots(figsize=(9, 5.2))
ax.barh([names[i] for i in order], [vals[i] for i in order],
        color=["#c0392b" if vals[i] < 0 else "#2e8b57" for i in order])
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("change in EVE for +1 bp ($M)")
ax.set_title(f"Bank DV01: {dv01(bs):,.0f} $M per bp (duration gap {dA - dL:.1f} years)", fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "fig2_dv01_by_line.png", dpi=150, bbox_inches="tight")
plt.close(fig)
