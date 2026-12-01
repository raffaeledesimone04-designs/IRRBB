"""
Step 6 - Hedging and balance-sheet strategies: no action vs five management levers.

Common random numbers: the SAME rate paths are used for every strategy, so differences
come from the strategy and not from simulation noise (as when computing Greeks).

Levers: 1 mortgage securitisation (-$30bn)   2 pay-fixed IRS ($70bn notional)
        3 deposit restructuring ($30bn)      4 FHLB liquidity enhancement (+$15bn)
        5 capital raise (+$2.1bn)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FIG, RES = ROOT / "figures", ROOT / "results"
FIG.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)

import matplotlib.pyplot as plt

from bank_model import (LEVERS, SCENARIO_HIKE, apply_strategy, base_balance_sheet, dv01, md_table, metrics,
                        model_params, simulate_cir)

par, base = model_params(), base_balance_sheet()
r = simulate_cir(SCENARIO_HIKE)          # one simulation, reused for every strategy
m = 12

cases = [("No action", ())] + [(f"Lever {i} only: {LEVERS[i]}", (i,)) for i in LEVERS] +         [("Full package (1-5)", (1, 2, 3, 4, 5))]
res, rows = {}, []
for name, levers in cases:
    bs = apply_strategy(base, levers) if levers else base
    M = metrics(r, bs, par)
    res[name] = M
    e, l = M["eve"][:, m], M["lcr"][:, m]
    rows.append([name, f"{M['nii'][:, m].mean():,.0f}", f"{e.mean():,.0f}", f"{(e <= 0).mean() * 100:.1f}%",
                 f"{M['cet1'][:, m].mean() * 100:.2f}%", f"{l.mean() * 100:.1f}%",
                 f"{(l < 1).mean() * 100:.1f}%", f"{dv01(bs):,.0f}"])
tab = md_table(["Strategy", "Mean NII ($M)", "Mean EVE ($M)", "P(EVE <= 0)", "Mean CET1", "Mean LCR",
                "P(LCR < 100%)", "DV01 ($M/bp)"], rows)
print(tab)
(RES / "06_strategies.md").write_text("### No action vs strategies at 12 months (same 100,000 paths)\n\n" + tab + "\n",
                                      encoding="utf-8")

N0, N1 = res["No action"], res["Full package (1-5)"]
fig, ax = plt.subplots(figsize=(9, 4.4))
ax.hist(N0["eve"][:, m] / 1000, bins=100, alpha=0.65, color="#c0392b", label="No action")
ax.hist(N1["eve"][:, m] / 1000, bins=100, alpha=0.65, color="#2e8b57", label="Full package")
ax.axvline(0, color="black", linewidth=1)
ax.set_xlabel("EVE at 12 months ($ billions)")
ax.set_title(f"P(EVE <= 0): {(N0['eve'][:, m] <= 0).mean() * 100:.1f}% -> "
             f"{(N1['eve'][:, m] <= 0).mean() * 100:.1f}% of scenarios", fontsize=10)
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "fig5_eve_before_after.png", dpi=150, bbox_inches="tight")
plt.close(fig)

four = [("Mean NII ($M)", lambda M: M["nii"][:, m].mean(), None),
        ("Mean EVE ($bn)", lambda M: M["eve"][:, m].mean() / 1000, 0),
        ("Mean LCR (%)", lambda M: M["lcr"][:, m].mean() * 100, 100),
        ("Mean CET1 (%)", lambda M: M["cet1"][:, m].mean() * 100, 7)]
fig, axes = plt.subplots(1, 4, figsize=(13, 3.6))
for ax, (title, f, thr) in zip(axes, four):
    v = [f(N0), f(N1)]
    ax.bar(["No\naction", "Full\npackage"], v, color=["#c0392b", "#2e8b57"])
    if thr is not None:
        ax.axhline(thr, color="black", linestyle="--", linewidth=1)
    for i, x in enumerate(v):
        ax.text(i, x, f"{x:,.1f}" if abs(x) < 100 else f"{x:,.0f}", ha="center",
                va="bottom" if x >= 0 else "top", fontsize=9)
    ax.set_title(title, fontsize=10)
fig.suptitle("12 months: no action vs full strategy package (dashed line = regulatory threshold)", fontsize=11)
fig.tight_layout()
fig.savefig(FIG / "fig6_no_action_vs_strategy.png", dpi=150, bbox_inches="tight")
plt.close(fig)
