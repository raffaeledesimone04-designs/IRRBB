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
RES = ROOT / "results"
RES.mkdir(exist_ok=True)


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
