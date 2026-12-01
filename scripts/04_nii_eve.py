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
FIG, RES = ROOT / "figures", ROOT / "results"
FIG.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)

import matplotlib.pyplot as plt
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

m = 12
n, e = M["nii"][:, m], M["eve"][:, m] / 1000
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2))
a1.hist(n, bins=80, color="#2f6fb0", alpha=0.8)
a1.axvline(nii0, color="black", linestyle="--", label=f"NII today {nii0:,.0f}")
a1.axvline(n.mean(), color="#c0392b", label=f"mean {n.mean():,.0f}")
a1.set_title(f"NII at 12 months: {(n < nii0).mean() * 100:.0f}% of scenarios below today", fontsize=10)
a1.set_xlabel("annualised NII ($M)")
a1.legend(fontsize=8)
a2.hist(e, bins=80, color="#8e44ad", alpha=0.8)
a2.axvline(0, color="black", label="equity wiped out")
a2.axvline(basel_limit / 1000, color="#c0392b", linestyle="--", label="Basel IRRBB threshold")
a2.axvline(eve0 / 1000, color="grey", linestyle=":", label="EVE today")
a2.set_title(f"EVE at 12 months: equity wiped out in {(e <= 0).mean() * 100:.0f}% of scenarios", fontsize=10)
a2.set_xlabel("EVE ($ billions)")
a2.legend(fontsize=8)
fig.suptitle("The IRRBB paradox: earnings hold, economic value does not", fontsize=11)
fig.tight_layout()
fig.savefig(FIG / "fig3_nii_eve_distributions.png", dpi=150, bbox_inches="tight")
plt.close(fig)
