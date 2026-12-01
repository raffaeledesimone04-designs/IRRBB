"""
Step 2 - Rates: simulate the Fed funds rate with the CIR model and validate the engine.

    r_next = r + a (b - r) dt + sigma sqrt(r dt) z
    - a (b - r) dt   : pulls the rate towards b = 4.25%
    - sigma sqrt(r)  : volatility grows with the level; the rate stays non-negative

Validation: simulated mean and std vs the exact CIR moments, and the error reduction
from antithetic variates.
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

from bank_model import (SCENARIO_BASE, SCENARIO_HIKE, RateParams, cir_mean, cir_variance,
                        md_table, simulate_cir)

SCEN = [("a = 0.5 (slow normalisation)", SCENARIO_BASE), ("a = 1.8 (hiking cycle)", SCENARIO_HIKE)]
out = []

# 1. Simulated vs exact mean, for 1, 4 and 12 Euler sub-steps per month
rows = []
for name, p in SCEN:
    sim = {s: simulate_cir(p, substeps=s) for s in (1, 4, 12)}
    for m in (6, 12, 24):
        rows.append([name, f"{m} months", f"{float(cir_mean(p, m / 12)) * 100:.3f}%"] +
                    [f"{sim[s][:, m].mean() * 100:.3f}%" for s in (1, 4, 12)])
tab = md_table(["Scenario", "Horizon", "Exact mean", "Sim. 1 step/month", "Sim. 4 steps/month",
                "Sim. 12 steps/month"], rows)
print(tab)
out.append("### Fed rate mean: simulation vs exact formula (100,000 paths)\n\n" + tab)

rows = []
for name, p in SCEN:
    r = simulate_cir(p, substeps=12)
    for m in (12, 24):
        rows.append([name, f"{m} months", f"{np.sqrt(float(cir_variance(p, m / 12))) * 100:.3f}%",
                     f"{r[:, m].std() * 100:.3f}%"])
tab = md_table(["Scenario", "Horizon", "Exact std", "Simulated std (12 steps/month)"], rows)
print("\n" + tab)
out.append("### Fed rate standard deviation\n\n" + tab)

# 2. Antithetic variates: dispersion of the 12m-mean estimate over 40 seeds
est = {True: [], False: []}
for seed in range(40):
    for anti in (True, False):
        p = RateParams(a=1.8, n=10_000, seed=seed)
        est[anti].append(simulate_cir(p, antithetic=anti, substeps=2)[:, 12].mean())
sd_a, sd_n = np.std(est[True]), np.std(est[False])
line = (f"Std error of the 12-month mean estimate (10,000 paths, 40 seeds): plain {sd_n * 100:.4f} pp, "
        f"antithetic {sd_a * 100:.4f} pp -> error reduced about {sd_n / sd_a:.1f}x.")
print("\n" + line)
out.append("### Antithetic variates\n\n" + line)
(RES / "02_rates.md").write_text("\n\n".join(out) + "\n", encoding="utf-8")

# 3. Figure: simulated rate paths, mean and 5-95% band
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
months = np.arange(25)
for ax, (title, p) in zip(axes, SCEN):
    r = simulate_cir(p, substeps=4) * 100
    ax.plot(months, r[:60].T, color="#9bb7d4", linewidth=0.6, alpha=0.7)
    ax.fill_between(months, np.percentile(r, 5, axis=0), np.percentile(r, 95, axis=0),
                    color="#2f6fb0", alpha=0.18, label="5th-95th percentile")
    ax.plot(months, r.mean(axis=0), color="#c0392b", linewidth=2, label="simulated mean")
    ax.plot(months, cir_mean(p, months / 12) * 100, "k--", linewidth=1, label="exact mean")
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("months")
    ax.legend(loc="lower right", fontsize=8)
axes[0].set_ylabel("Fed funds rate (%)")
fig.suptitle("CIR-simulated Fed funds rate: 60 of 100,000 paths", fontsize=11)
fig.tight_layout()
fig.savefig(FIG / "fig1_cir_rate_paths.png", dpi=150, bbox_inches="tight")
plt.close(fig)
