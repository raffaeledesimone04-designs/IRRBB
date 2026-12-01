"""
Step 4 - Earnings vs value: NII and EVE distributions under the hiking scenario.

NII = interest income - interest expense over one year (fixed assets do not reprice,
      deposits reprice slowly).
EVE = PV(assets) - PV(liabilities) (long fixed-rate assets lose more value than short deposits).
Basel IRRBB outlier test: EVE loss > 15% of Tier 1.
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
r = simulate_cir(SCENARIO_HIKE)
M = metrics(r, bs, par)
nii0, eve0 = M["nii"][0, 0], M["eve"][0, 0]
basel_limit = eve0 - 0.15 * bs.tier1

rows = []
for m in HORIZONS:
    n, e = M["nii"][:, m], M["eve"][:, m]
    rows.append([f"{m} months", f"{r[:, m].mean() * 100:.2f}%", f"{np.percentile(r[:, m], 95) * 100:.2f}%",
                 f"{n.mean():,.0f}", f"{nii0 - np.percentile(n, 5):,.0f}", f"{(n < nii0).mean() * 100:.1f}%",
                 f"{e.mean():,.0f}", f"{(e.mean() - eve0) / bs.tier1 * 100:.0f}%",
                 f"{(e <= 0).mean() * 100:.1f}%", f"{(e < basel_limit).mean() * 100:.1f}%"])
tab = md_table(["Horizon", "Mean Fed", "Fed P95", "Mean NII ($M)", "NII-at-risk ($M)*", "P(NII < initial)",
                "Mean EVE ($M)", "dEVE / Tier 1", "P(EVE <= 0)", "P(loss > 15% Tier 1)"], rows)
note = (f"Initial NII (annualised) {nii0:,.0f} $M; initial EVE {eve0:,.0f} $M (= book equity); "
        f"Tier 1 {bs.tier1:,.0f} $M; Basel IRRBB threshold: EVE below {basel_limit:,.0f} $M.\n"
        "*NII-at-risk = initial NII - 5th percentile of NII. A negative value means that even in the "
        "worst 5% of scenarios NII is above today's level.")
print(tab, "\n\n", note)
(RES / "04_nii_eve.md").write_text("### NII and EVE, hiking-cycle scenario (100,000 paths)\n\n" + tab +
                                   "\n\n" + note + "\n", encoding="utf-8")
