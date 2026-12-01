"""
Step 5 - Capital (CET1) and liquidity (LCR) on the same rate paths.

CET1 = CET1 capital / RWA. Grows with retained earnings; unrealised losses on loans and
       HTM securities are not deducted, so it looks healthy while EVE collapses.
LCR  = HQLA / 30-day net outflows (Basel minimum 100%). Securities count at market value and
       uninsured deposits run off faster as rates rise.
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

from bank_model import HORIZONS, SCENARIO_HIKE, base_balance_sheet, md_table, metrics, model_params, simulate_cir

bs, par = base_balance_sheet(), model_params()
M = metrics(simulate_cir(SCENARIO_HIKE), bs, par)

rows = []
for m in HORIZONS:
    c, l = M["cet1"][:, m], M["lcr"][:, m]
    rows.append([f"{m} months", f"{c.mean() * 100:.2f}%", f"{np.percentile(c, 5) * 100:.2f}%",
                 f"{(c < 0.07).mean() * 100:.1f}%", f"{l.mean() * 100:.1f}%",
                 f"{np.percentile(l, 5) * 100:.1f}%", f"{(l < 1).mean() * 100:.1f}%"])
tab = md_table(["Horizon", "Mean CET1", "CET1 P5", "P(CET1 < 7%)", "Mean LCR", "LCR P5", "P(LCR < 100%)"], rows)
note = f"Starting point: CET1 {M['cet1'][0, 0] * 100:.2f}% (CET1 / RWA at 31/12/2021), LCR {M['lcr'][0, 0] * 100:.1f}%."
print(tab, "\n\n", note)
(RES / "05_capital_liquidity.md").write_text("### CET1 and LCR, hiking-cycle scenario\n\n" + tab + "\n\n" + note + "\n",
                                             encoding="utf-8")

m = 12
c, l = M["cet1"][:, m] * 100, M["lcr"][:, m] * 100
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2))
a1.hist(c, bins=80, color="#2e8b57", alpha=0.8)
a1.axvline(7, color="#c0392b", linestyle="--", label="Basel III minimum 7%")
a1.set_title("CET1 at 12 months: compliant on paper", fontsize=10)
a1.set_xlabel("CET1 / RWA (%)")
a1.legend(fontsize=8)
a2.hist(l, bins=80, color="#d68910", alpha=0.8)
a2.axvline(100, color="#c0392b", linestyle="--", label="Basel III minimum 100%")
a2.set_title(f"LCR at 12 months: below 100% in {(l < 100).mean() * 100:.0f}% of scenarios", fontsize=10)
a2.set_xlabel("LCR (%)")
a2.legend(fontsize=8)
fig.tight_layout()
fig.savefig(FIG / "fig4_cet1_lcr.png", dpi=150, bbox_inches="tight")
plt.close(fig)
