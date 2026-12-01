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
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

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
