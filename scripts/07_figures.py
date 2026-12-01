"""
Step 7 - Figures: the four charts shown in the README, saved to figures/.

All charts use the hiking-cycle scenario and the same 100,000 rate paths.
Lines are means; shaded bands are the 5th-95th (light) and 25th-75th (dark) percentiles.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

import matplotlib.pyplot as plt
import numpy as np

from bank_model import (SCENARIO_HIKE, apply_strategy, base_balance_sheet, cir_mean, metrics, model_params,
                        simulate_cir)

# --- style -----------------------------------------------------------------
BLUE, BLUE_LIGHT, ORANGE = "#257de0", "#a8cbf3", "#f47230"
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": INK_2, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
    "grid.color": GRID, "grid.linewidth": 0.8, "legend.frameon": False, "figure.dpi": 100,
})
MONTHS = np.arange(25)


def fan(ax, x, data, color=BLUE, label="mean"):
    """Mean line with 25-75 and 5-95 percentile bands."""
    p5, p25, p75, p95 = np.percentile(data, [5, 25, 75, 95], axis=0)
    ax.fill_between(x, p5, p95, color=color, alpha=0.15, linewidth=0, label="5th-95th pct")
    ax.fill_between(x, p25, p75, color=color, alpha=0.30, linewidth=0, label="25th-75th pct")
    ax.plot(x, data.mean(axis=0), color=color, linewidth=2, label=label)


def threshold(ax, y, text):
    ax.axhline(y, color=INK, linestyle="--", linewidth=1)
    ax.annotate(text, xy=(24, y), xytext=(0, 4), textcoords="offset points", ha="right", fontsize=9, color=INK)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


bs, par = base_balance_sheet(), model_params()
r = simulate_cir(SCENARIO_HIKE)
M = metrics(r, bs, par)

# --- Figure 1: simulated Fed funds rate ------------------------------------
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(MONTHS, r[:5].T * 100, color="#b0b0b0", linewidth=0.8)
ax.plot([], [], color="#b0b0b0", linewidth=0.8, label="five sample paths")
fan(ax, MONTHS, r * 100, label="simulated mean")
ax.plot(MONTHS, cir_mean(SCENARIO_HIKE, MONTHS / 12) * 100, color=INK, linestyle=":", linewidth=1.5,
        label="exact CIR mean")
ax.set_title("100,000 Monte Carlo paths of the Fed funds rate (CIR)")
ax.set_xlabel("months from December 2021")
ax.set_ylabel("Fed funds rate (%)")
ax.set_xlim(0, 24)
ax.legend(loc="upper left", fontsize=9)
save(fig, "fig1_rate_paths.png")

# --- Figure 2: earnings hold, value collapses ------------------------------
basel = (M["eve"][0, 0] - 0.15 * bs.tier1) / 1000
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
fan(a1, MONTHS, M["nii"] / 1000)
a1.set_title("Net interest income: stable")
a1.set_ylabel("annualised NII ($bn)")
a1.set_ylim(0, 8)
fan(a2, MONTHS, M["eve"] / 1000)
threshold(a2, basel, "Basel IRRBB outlier threshold")
threshold(a2, 0, "equity wiped out")
a2.set_title("Economic value of equity: collapses")
a2.set_ylabel("EVE ($bn)")
for a in (a1, a2):
    a.set_xlabel("months")
    a.set_xlim(0, 24)
a1.legend(loc="lower left", fontsize=9)
save(fig, "fig2_nii_vs_eve.png")

# --- Figure 3: the accounting illusion -------------------------------------
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
fan(a1, MONTHS, M["cet1"] * 100)
threshold(a1, 7, "Basel III minimum 7%")
a1.set_ylim(0, 14)
a1.set_title("CET1 ratio: looks safe")
a1.set_ylabel("CET1 / RWA (%)")
fan(a2, MONTHS, M["lcr"] * 100)
threshold(a2, 100, "Basel III minimum 100%")
a2.set_ylim(0, 130)
a2.set_title("Liquidity coverage ratio: breached")
a2.set_ylabel("LCR (%)")
for a in (a1, a2):
    a.set_xlabel("months")
    a.set_xlim(0, 24)
a1.legend(loc="lower left", fontsize=9)
save(fig, "fig3_cet1_vs_lcr.png")

# --- Figure 4: strategies compared at 12 months ----------------------------
m = 12
cases = [("No action", ()), ("Securitisation", (1,)), ("Pay-fixed swap", (2,)), ("Deposit restructuring", (3,)),
         ("FHLB liquidity", (4,)), ("Capital raise", (5,)), ("Full package", (1, 2, 3, 4, 5))]
p_eve, lcr_mean = [], []
for _, lev in cases:
    Ms = metrics(r, apply_strategy(bs, lev) if lev else bs, par)
    p_eve.append((Ms["eve"][:, m] <= 0).mean() * 100)
    lcr_mean.append(Ms["lcr"][:, m].mean() * 100)
names = [c[0] for c in cases][::-1]
colors = (["#b0b0b0"] + [BLUE_LIGHT] * 5 + [BLUE])[::-1]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
for ax, vals, title, thr in [(a1, p_eve[::-1], "Probability that equity is wiped out (%)", None),
                             (a2, lcr_mean[::-1], "Mean LCR (%), dashed line = 100% minimum", 100)]:
    ax.barh(names, vals, color=colors, height=0.65)
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, f"{v:.1f}%" if v < 100 or ax is a1 else f"{v:.0f}%",
                va="center", fontsize=9, color=INK)
    if thr:
        ax.axvline(thr, color=INK, linestyle="--", linewidth=1)
    ax.set_title(title)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlim(0, max(vals) * 1.15)
fig.suptitle("Hedging strategies at 12 months, on the same 100,000 rate paths", x=0.01, ha="left",
             fontsize=11, color=INK_2)
save(fig, "fig4_strategies.png")
print("Saved 4 figures to figures/")
