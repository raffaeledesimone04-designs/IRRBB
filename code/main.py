"""
First Republic Bank - interest rate risk Monte Carlo.

Run:   python code/main.py
Writes tables to results/ and charts to figures/.
"""
from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("FRB_DATA_DIR", ROOT / "data"))
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
RESULTS_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

HORIZONS = [6, 12, 18, 24]


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


# Section 1 - Data: read the balance sheet and income statement from the Excel files, check they add up

BS, IS, DEP, CAP = "Balance_Sheets.xlsx", "Income_Statement.xlsx", "Deposits_and_Funding.xlsx", "Regulatory_Capital.xlsx"


class ExcelData:
    def __init__(self, folder: Path = DATA_DIR):
        self.folder = Path(folder)
        self._sheets = {}
        self.v: dict[str, float] = {}
        self.source: list[tuple] = []

    def _sheet(self, file: str, sheet: str):
        if (file, sheet) not in self._sheets:
            path = self.folder / file
            if not path.exists():
                raise FileNotFoundError(f"Missing {path}. Put the Excel files in data/, "
                                        f"or set the FRB_DATA_DIR environment variable.")
            self._sheets[(file, sheet)] = openpyxl.load_workbook(path, data_only=True)[sheet]
        return self._sheets[(file, sheet)]

    def read(self, key: str, file: str, sheet: str, row: str, column: str, header_row: int) -> float:
        ws = self._sheet(file, sheet)
        col = next((c.column for c in ws[header_row]
                    if c.value is not None and str(c.value).strip() == column), None)
        if col is None:
            raise KeyError(f"{file}/{sheet}: column '{column}' not found in row {header_row}")
        for r in range(1, ws.max_row + 1):
            label = ws.cell(r, 1).value
            if label is not None and str(label).strip() == row:
                cell = ws.cell(r, col)
                if not isinstance(cell.value, (int, float)):
                    raise ValueError(f"{file}/{sheet}: '{row}' / '{column}' is not a number")
                self.v[key] = float(cell.value)
                self.source.append((key, float(cell.value), file, sheet, cell.coordinate))
                return float(cell.value)
        raise KeyError(f"{file}/{sheet}: row '{row}' not found")


def load_data(folder: Path = DATA_DIR) -> ExcelData:
    d = ExcelData(folder)
    bs = lambda k, row: d.read(k, BS, "BS 31 Dec 2021", row, "31 Dec 2021", 4)
    bs("cash", "Cash and cash equivalents")
    bs("afs", "Debt securities available-for-sale (AFS)")
    bs("htm", "Debt securities held-to-maturity (HTM), net")
    bs("equity_sec", "Equity securities (fair value)")
    bs("single_family", "Single family")
    bs("heloc", "Home equity lines of credit")
    bs("sf_construction", "Single family construction")
    bs("multifamily", "Multifamily")
    bs("cre", "Commercial real estate")
    bs("mf_construction", "Multifamily/commercial construction")
    bs("capital_call", "Capital call lines of credit")
    bs("tax_exempt", "Tax-exempt")
    bs("other_business", "Other business (a)")
    bs("ppp", "Paycheck Protection Program (PPP) (a)")
    bs("stock_secured", "Stock secured")
    bs("other_secured", "Other secured")
    bs("unsecured", "Unsecured")
    bs("allowance", "Allowance for credit losses")
    bs("life_insurance", "Investments in life insurance")
    bs("tax_credit", "Tax credit investments")
    bs("premises", "Premises, equipment and leasehold improvements, net")
    bs("goodwill", "Goodwill and other intangible assets")
    bs("other_assets", "Other assets")
    bs("total_assets", "TOTAL ASSETS")
    bs("dep_nib", "Noninterest-bearing checking")
    bs("dep_ib_checking", "Interest-bearing checking")
    bs("dep_money_market", "Money market checking")
    bs("dep_mm_savings", "Money market savings and passbooks")
    bs("dep_cd", "Certificates of deposit (b)")
    bs("dep_total", "Total deposits")
    bs("fhlb", "Long-term FHLB advances")
    bs("senior", "Senior notes")
    bs("subordinated", "Subordinated notes")
    bs("other_liabilities", "Other liabilities")
    bs("equity", "TOTAL SHAREHOLDERS' EQUITY")
    inc = lambda k, row, col="Q4 2021": d.read(k, IS, "Income Statement", row, col, 4)
    inc("int_income_q4", "Total interest income")
    inc("int_exp_deposits_q4", "Deposits")
    inc("int_exp_borrowings_q4", "Borrowings")
    inc("net_income_q4", "NET INCOME")
    inc("pref_div_q4", "Dividends on preferred stock")
    inc("pretax_income_fy22", "Income before income taxes", "FY 2022")
    inc("tax_fy22", "Provision for income taxes", "FY 2022")
    dp = lambda k, row: d.read(k, DEP, "Deposits and Funding", row, "31 Dec 2021", 5)
    dp("dep_total_call", "Total deposits")
    dp("dep_uninsured", "Estimated uninsured deposits")
    cp = lambda k, row: d.read(k, CAP, "Regulatory Capital", row, "31 Dec 2021", 4)
    cp("cet1", "Common Equity Tier 1 capital")
    cp("tier1", "Tier 1 capital")
    cp("rwa", "Risk-weighted assets (RWA)")
    return d


def reconcile(d: ExcelData) -> list[str]:
    v, out = d.v, []
    asset_keys = ["cash", "afs", "htm", "equity_sec", "single_family", "heloc", "sf_construction",
                  "multifamily", "cre", "mf_construction", "capital_call", "tax_exempt", "other_business",
                  "ppp", "stock_secured", "other_secured", "unsecured", "allowance", "life_insurance",
                  "tax_credit", "premises", "goodwill", "other_assets"]
    assets = sum(v[k] for k in asset_keys)
    out.append(f"Sum of asset items {assets:,.0f} vs total assets {v['total_assets']:,.0f}")
    assert abs(assets - v["total_assets"]) < 0.5, "assets do not reconcile"
    dep = v["dep_nib"] + v["dep_ib_checking"] + v["dep_money_market"] + v["dep_mm_savings"] + v["dep_cd"]
    out.append(f"Sum of the 5 deposit lines {dep:,.0f} vs total deposits {v['dep_total']:,.0f}")
    assert abs(dep - v["dep_total"]) < 0.5, "deposits do not reconcile"
    liab = dep + v["fhlb"] + v["senior"] + v["subordinated"] + v["other_liabilities"]
    out.append(f"Liabilities {liab:,.0f} + equity {v['equity']:,.0f} = {liab + v['equity']:,.0f} "
               f"vs total assets {v['total_assets']:,.0f}")
    assert abs(liab + v["equity"] - v["total_assets"]) < 0.5, "assets != liabilities + equity"
    assert abs(v["dep_total"] - v["dep_total_call"]) < 0.5, "deposits: 10-K and Call Report differ"
    return out


# Section 2 - Interest rates: CIR model for the Fed funds rate, Monte Carlo simulation

@dataclass
class RateParams:
    r0: float = 0.0025       # [DATA]
    a: float = 1.8           # [ASSUMPTION]
    b: float = 0.0425        # [ASSUMPTION]
    sigma: float = 0.08      # [ASSUMPTION]
    months: int = 24
    n: int = 100_000
    seed: int = 42


SCENARIO_BASE = RateParams(a=0.5)
SCENARIO_HIKE = RateParams(a=1.8)


def simulate_cir(p: RateParams, antithetic: bool = True, substeps: int = 4) -> np.ndarray:
    rng = np.random.default_rng(p.seed)
    dt = 1 / 12 / substeps
    steps = p.months * substeps
    if antithetic:
        z = rng.standard_normal((p.n // 2, steps))
        z = np.vstack([z, -z])
    else:
        z = rng.standard_normal((p.n, steps))
    r = np.empty((z.shape[0], p.months + 1))
    r[:, 0] = p.r0
    cur = np.full(z.shape[0], p.r0)
    for t in range(steps):
        rp = np.maximum(cur, 0.0)
        cur = np.maximum(cur + p.a * (p.b - rp) * dt + p.sigma * np.sqrt(rp * dt) * z[:, t], 0.0)
        if (t + 1) % substeps == 0:
            r[:, (t + 1) // substeps] = cur
    return r


def cir_mean(p: RateParams, t_years):
    return p.b + (p.r0 - p.b) * np.exp(-p.a * np.asarray(t_years))


def cir_variance(p: RateParams, t_years):
    e = np.exp(-p.a * np.asarray(t_years))
    return (p.r0 * p.sigma**2 / p.a * (e - e**2)
            + p.b * p.sigma**2 / (2 * p.a) * (1 - e) ** 2)


# Section 3 - Balance sheet: assets and liabilities with durations, deposit betas and model assumptions

@dataclass
class ModelParams:
    rho: float = 0.8              # [ASSUMPTION]
    k_deposits: float = 0.25      # [ASSUMPTION]
    migration: float = 0.05       # [ASSUMPTION]
    tax: float = 0.22             # [DATA]
    ni0: float = 1600.0           # [DATA]
    pref_div: float = 128.0       # [DATA]
    payout: float = 0.25          # [ASSUMPTION]
    f0: float = 0.25              # [ASSUMPTION]
    k_run: float = 0.05           # [ASSUMPTION]
    f_max: float = 0.80           # [ASSUMPTION]
    f_insured: float = 0.05       # [ASSUMPTION]
    haircut_sec: float = 0.85     # [ASSUMPTION]


@dataclass
class BalanceSheet:
    assets: list
    liabilities: list
    uninsured_share: float
    cet1: float
    tier1: float
    rwa: float
    y_fix: float
    swap_notional: float = 0.0
    swap_rate: float = 0.02
    swap_duration: float = 7.0

    @property
    def total_assets(self):
        return sum(x["amount"] for x in self.assets)

    @property
    def total_liabilities(self):
        return sum(x["amount"] for x in self.liabilities)

    @property
    def equity(self):
        return self.total_assets - self.total_liabilities

    @property
    def deposits(self):
        return sum(x["amount"] for x in self.liabilities if x["type"] == "dep")


def base_balance_sheet(d: ExcelData) -> BalanceSheet:
    v = d.v
    r0 = RateParams().r0
    int_income_0 = v["int_income_q4"] * 4
    int_exp_dep_0 = v["int_exp_deposits_q4"] * 4
    int_exp_borr_0 = v["int_exp_borrowings_q4"] * 4
    var_loans = (v["heloc"] + v["sf_construction"] + v["capital_call"] + v["other_business"] + v["ppp"]
                 + v["stock_secured"] + v["other_secured"] + v["unsecured"])
    assets = [
        dict(name="Cash and equivalents",    amount=v["cash"],            type="var", D=0.0, spread=0.0, hqla=1.0),
        dict(name="Securities (AFS+HTM+eq)", amount=v["afs"] + v["htm"] + v["equity_sec"],
             type="fix", D=8.0, hqla="securities"),
        dict(name="Single-family mortgages", amount=v["single_family"],   type="fix", D=11.0),
        dict(name="Multifamily and CRE",     amount=v["multifamily"] + v["cre"] + v["mf_construction"],
             type="fix", D=7.0),
        dict(name="Tax-exempt loans",        amount=v["tax_exempt"],      type="fix", D=8.0),
        dict(name="Floating-rate loans",     amount=var_loans,            type="var", D=0.5, spread=0.0225),
        dict(name="Other assets (net)",      amount=v["other_assets"] + v["allowance"] + v["life_insurance"]
             + v["tax_credit"] + v["premises"] + v["goodwill"], type="nr", D=0.0),
    ]
    c0 = int_exp_dep_0 / (v["dep_ib_checking"] + v["dep_money_market"] + v["dep_mm_savings"] + v["dep_cd"])
    cost_borr = int_exp_borr_0 / (v["fhlb"] + v["senior"] + v["subordinated"])
    liabilities = [
        dict(name="Noninterest-bearing checking", amount=v["dep_nib"],         type="dep", D=0.9, beta=0.00, c0=0.00, nib=True),
        dict(name="Interest-bearing checking",     amount=v["dep_ib_checking"], type="dep", D=0.5, beta=0.30, c0=c0),
        dict(name="Money market checking",         amount=v["dep_money_market"],type="dep", D=0.25, beta=0.50, c0=c0),
        dict(name="Money market savings",          amount=v["dep_mm_savings"], type="dep", D=0.25, beta=0.50, c0=c0),
        dict(name="Certificates of deposit",       amount=v["dep_cd"],         type="dep", D=1.0, beta=0.90, c0=c0),
        dict(name="Long-term FHLB advances",       amount=v["fhlb"],           type="fix", D=2.0, cost=cost_borr),
        dict(name="Senior notes",                  amount=v["senior"],         type="fix", D=4.0, cost=cost_borr),
        dict(name="Subordinated notes",             amount=v["subordinated"],  type="fix", D=5.0, cost=cost_borr),
        dict(name="Other liabilities",             amount=v["other_liabilities"], type="nr", D=0.0),
    ]
    var_income = sum(x["amount"] * (r0 + x.get("spread", 0.0)) for x in assets if x["type"] == "var")
    fixed = sum(x["amount"] for x in assets if x["type"] == "fix")
    y_fix = (int_income_0 - var_income) / fixed
    return BalanceSheet(assets, liabilities, uninsured_share=v["dep_uninsured"] / v["dep_total_call"],
                        cet1=v["cet1"], tier1=v["tier1"], rwa=v["rwa"], y_fix=y_fix)


# Section 4 - Risk metrics: NII, EVE, DV01, CET1 and LCR

def _lagged_rate(r: np.ndarray, k: float) -> np.ndarray:
    rs = np.empty_like(r)
    rs[:, 0] = r[:, 0]
    for t in range(1, r.shape[1]):
        rs[:, t] = rs[:, t - 1] + k * (r[:, t] - rs[:, t - 1])
    return rs


def nii(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    r0 = r[:, [0]]
    rs = _lagged_rate(r, par.k_deposits)
    income = 0.0
    for x in bs.assets:
        if x["type"] == "var":
            income = income + x["amount"] * (r + x["spread"])
        elif x["type"] == "fix":
            income = income + x["amount"] * bs.y_fix
    expense, nib = 0.0, 0.0
    for y in bs.liabilities:
        if y["type"] == "dep":
            expense = expense + y["amount"] * np.maximum(y["c0"] + y["beta"] * (rs - r0), 0.0)
            if y.get("nib"):
                nib += y["amount"]
        elif y["type"] == "fix":
            expense = expense + y["amount"] * y["cost"]
    share = np.clip(par.migration * (rs - r0) * 100, 0.0, 0.5)
    expense = expense + nib * share * np.maximum(0.0009 + 0.5 * (rs - r0), 0.0)
    swap = bs.swap_notional * (r - bs.swap_rate)
    return income - expense + swap


def long_rate_shock(r: np.ndarray, par: ModelParams) -> np.ndarray:
    return par.rho * (r - r[:, [0]])


def eve(dy: np.ndarray, bs: BalanceSheet) -> np.ndarray:
    A = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.assets)
    L = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.liabilities)
    S = bs.swap_notional * (1 - np.exp(-bs.swap_duration * dy))
    return A - L + S


def dv01(bs: BalanceSheet) -> float:
    h = 0.0001
    return float((eve(np.array(h), bs) - eve(np.array(-h), bs)) / 2)


def cet1_ratio(nii_ann: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    ni_path = par.ni0 + (nii_ann - nii_ann[:, [0]]) * (1 - par.tax)
    retained = np.maximum(ni_path - par.pref_div, 0.0) * (1 - par.payout) / 12
    cumulative = np.cumsum(retained[:, 1:], axis=1)
    cet1_path = bs.cet1 + np.hstack([np.zeros((nii_ann.shape[0], 1)), cumulative])
    return cet1_path / bs.rwa


def lcr(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    dy = long_rate_shock(r, par)
    hqla = 0.0
    for x in bs.assets:
        h = x.get("hqla")
        if h is None:
            continue
        weight = par.haircut_sec if h == "securities" else h
        hqla = hqla + x["amount"] * weight * np.exp(-x["D"] * dy)
    uninsured = bs.uninsured_share * bs.deposits
    insured = bs.deposits - uninsured
    run_off_rate = np.clip(par.f0 + par.k_run * (r - r[:, [0]]) * 100, par.f0, par.f_max)
    outflows = run_off_rate * uninsured + par.f_insured * insured
    return hqla / outflows


def compute_metrics(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> dict:
    n = nii(r, bs, par)
    return dict(r=r, nii=n, eve=eve(long_rate_shock(r, par), bs),
                cet1=cet1_ratio(n, bs, par), lcr=lcr(r, bs, par))


# Section 5 - Strategies: the five balance-sheet actions

LEVERS = {
    1: "Mortgage securitisation ($30bn)",
    2: "Pay-fixed interest rate swap ($70bn)",
    3: "Deposit restructuring ($30bn)",
    4: "FHLB liquidity enhancement (+$15bn)",
    5: "Capital raise (+$2.1bn)",
}


def _find(items, name_prefix):
    return next(x for x in items if x["name"].startswith(name_prefix))


def apply_strategy(bs: BalanceSheet, levers=(1, 2, 3, 4, 5)) -> BalanceSheet:
    b = copy.deepcopy(bs)
    if 1 in levers:
        _find(b.assets, "Single-family")["amount"] -= 30000
        _find(b.assets, "Cash")["amount"] += 30000
    if 2 in levers:
        b.swap_notional = 70000
    if 3 in levers:
        uninsured = b.uninsured_share * b.deposits
        b.uninsured_share = (uninsured - 30000) / b.deposits
        mm = [_find(b.liabilities, "Money market checking"), _find(b.liabilities, "Money market savings")]
        total = sum(x["amount"] for x in mm)
        for x in mm:
            x["amount"] -= 30000 * x["amount"] / total
        b.liabilities.append(dict(name="Term deposits (lever 3)", amount=30000, type="dep",
                                  D=1.5, beta=0.0, c0=0.01))
    if 4 in levers:
        b.liabilities.append(dict(name="New FHLB advances (lever 4)", amount=15000, type="fix", D=1.0, cost=0.02))
        _find(b.assets, "Cash")["amount"] += 15000
    if 5 in levers:
        _find(b.assets, "Cash")["amount"] += 2100
        b.cet1 += 2100
    return b


# Section 6 - Run: tables in results/ and charts in figures/

if __name__ == "__main__":
    print("=== 1. Loading and reconciling data ===")
    data = load_data()
    print(f"Read {len(data.v)} values from {data.folder}")
    checks = reconcile(data)
    for c in checks:
        print("  OK -", c)
    bs = base_balance_sheet(data)
    par = ModelParams(tax=data.v["tax_fy22"] / data.v["pretax_income_fy22"],
                       ni0=data.v["net_income_q4"] * 4, pref_div=data.v["pref_div_q4"] * 4)
    audit_rows = [[k, f"{val:,.0f}" if abs(val) >= 10 else f"{val}", f, sheet, cell]
                  for k, val, f, sheet, cell in data.source]
    (RESULTS_DIR / "01_data.md").write_text(
        "### Inputs read from data/ (31/12/2021 and Q4 2021, $ millions)\n\n"
        + md_table(["Item", "Value ($M)", "File", "Sheet", "Cell"], audit_rows)
        + "\n\n### Reconciliation checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n",
        encoding="utf-8")

    print("\n=== 2. Simulating 100,000 Fed-rate paths (CIR) ===")
    r = simulate_cir(SCENARIO_HIKE)
    sim_mean_12m, exact_mean_12m = r[:, 12].mean() * 100, float(cir_mean(SCENARIO_HIKE, 1.0)) * 100
    print(f"12-month mean rate: simulated {sim_mean_12m:.3f}% vs exact CIR formula {exact_mean_12m:.3f}%")
    (RESULTS_DIR / "02_rates.md").write_text(
        "### Validation: simulated vs exact CIR mean (100,000 paths)\n\n"
        f"- 12-month mean rate: simulated {sim_mean_12m:.3f}% vs exact {exact_mean_12m:.3f}%\n"
        f"- 24-month mean rate: simulated {r[:, 24].mean() * 100:.3f}% vs exact "
        f"{float(cir_mean(SCENARIO_HIKE, 2.0)) * 100:.3f}%\n", encoding="utf-8")

    print("\n=== 3. Duration gap and DV01 ===")
    dA = sum(x["amount"] * x["D"] for x in bs.assets) / bs.total_assets
    dL = sum(x["amount"] * x["D"] for x in bs.liabilities) / bs.total_liabilities
    bank_dv01 = dv01(bs)
    print(f"Asset duration {dA:.2f}y, liability duration {dL:.2f}y, gap {dA - dL:.2f}y, DV01 {bank_dv01:,.0f} $M/bp")
    (RESULTS_DIR / "03_duration_dv01.md").write_text(
        f"### Duration gap and DV01\n\n- Asset duration: {dA:.2f} years\n- Liability duration: {dL:.2f} years\n"
        f"- Duration gap: {dA - dL:.2f} years\n- DV01: {bank_dv01:,.0f} $M per +1bp "
        f"(roughly {bank_dv01 * 100:,.0f} $M for a +100bp move)\n", encoding="utf-8")

    print("\n=== 4-5. NII, EVE, CET1, LCR across 100,000 scenarios ===")
    M = compute_metrics(r, bs, par)
    basel_limit = M["eve"][0, 0] - 0.15 * bs.tier1
    rows = []
    for m in HORIZONS:
        n_, e_, c_, l_ = M["nii"][:, m], M["eve"][:, m], M["cet1"][:, m], M["lcr"][:, m]
        rows.append([f"{m}m", f"{r[:, m].mean() * 100:.2f}%", f"{n_.mean():,.0f}", f"{e_.mean():,.0f}",
                     f"{(e_ <= 0).mean() * 100:.1f}%", f"{c_.mean() * 100:.2f}%", f"{l_.mean() * 100:.1f}%",
                     f"{(l_ < 1).mean() * 100:.1f}%"])
    tab = md_table(["Horizon", "Mean Fed rate", "Mean NII", "Mean EVE", "P(EVE<=0)", "Mean CET1", "Mean LCR",
                    "P(LCR<100%)"], rows)
    print(tab)
    (RESULTS_DIR / "04_nii_eve.md").write_text("### NII and EVE, hiking scenario (100,000 paths)\n\n" + tab + "\n",
                                               encoding="utf-8")
    (RESULTS_DIR / "05_capital_liquidity.md").write_text(
        "### CET1 and LCR, hiking scenario (100,000 paths)\n\n" + tab + "\n", encoding="utf-8")

    print("\n=== 6. Comparing five strategies (common random numbers) ===")
    m = 12
    cases = [("No action", ())] + [(f"Lever {i}: {LEVERS[i]}", (i,)) for i in LEVERS] + \
            [("Full package (1-5)", (1, 2, 3, 4, 5))]
    strat_rows = []
    for name, levers in cases:
        b2 = apply_strategy(bs, levers) if levers else bs
        Ms = compute_metrics(r, b2, par)
        e_, l_ = Ms["eve"][:, m], Ms["lcr"][:, m]
        strat_rows.append([name, f"{Ms['nii'][:, m].mean():,.0f}", f"{e_.mean():,.0f}", f"{(e_ <= 0).mean() * 100:.1f}%",
                           f"{Ms['cet1'][:, m].mean() * 100:.2f}%", f"{l_.mean() * 100:.1f}%", f"{dv01(b2):,.0f}"])
    tab2 = md_table(["Strategy", "Mean NII ($M)", "Mean EVE ($M)", "P(EVE<=0)", "Mean CET1", "Mean LCR",
                     "DV01 ($M/bp)"], strat_rows)
    print(tab2)
    (RESULTS_DIR / "06_strategies.md").write_text(
        "### Strategies at 12 months, same 100,000 rate paths\n\n" + tab2 + "\n", encoding="utf-8")

    print("\n=== 7. Drawing charts into figures/ ===")
    full = apply_strategy(bs)
    Mf = compute_metrics(r, full, par)
    ba_rows = []
    for label, MM, bb in (("No action", M, bs), ("All five combined", Mf, full)):
        for m_ in (12, 24):
            e_, l_ = MM["eve"][:, m_], MM["lcr"][:, m_]
            ba_rows.append([label, f"{m_}m", f"{MM['nii'][:, m_].mean():,.0f}", f"{e_.mean():,.0f}",
                            f"{(e_ <= 0).mean() * 100:.1f}%", f"{MM['cet1'][:, m_].mean() * 100:.2f}%",
                            f"{l_.mean() * 100:.1f}%", f"{(l_ < 1).mean() * 100:.1f}%", f"{dv01(bb):,.0f}"])
    tab3 = md_table(["", "Horizon", "Mean NII ($M)", "Mean EVE ($M)", "P(EVE<=0)", "Mean CET1", "Mean LCR",
                     "P(LCR<100%)", "DV01 ($M/bp)"], ba_rows)
    print(tab3)
    (RESULTS_DIR / "07_before_after.md").write_text(
        "### Before and after, same 100,000 rate paths\n\n" + tab3 + "\n", encoding="utf-8")

    RED_BAR, BLUE_BAR, DARKRED, PATH_BLUE = "#e05a5a", "#6ec6ff", "#8b0000", "#1f77b4"
    INK = "#191919"
    RED, NAVY, STEEL, SLATE, MIST = "#c00000", "#10294a", "#3d5a80", "#8d97a6", "#a9b4c2"
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.grid": True,
        "grid.color": "#e0e0e0", "grid.linewidth": 0.7, "legend.frameon": True, "legend.framealpha": 0.9,
        "legend.fontsize": 8, "figure.dpi": 100,
    })
    MONTHS = np.arange(25)
    m = 12

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / name, dpi=200, bbox_inches="tight")
        plt.close(fig)

    def hist_bars(ax, x, thr, nbins=40):
        w = (x.max() - x.min()) / nbins
        start = thr - np.ceil((thr - x.min()) / w) * w
        counts, edges = np.histogram(x, bins=np.arange(start, x.max() + w, w))
        centers = (edges[:-1] + edges[1:]) / 2
        ax.bar(centers, counts, width=np.diff(edges), edgecolor="black", linewidth=0.7,
               color=[RED_BAR if c < thr else BLUE_BAR for c in centers])
        ax.set_ylabel("Frequency (Number of Scenarios)")

    def spaghetti(ax, Y, n_show=200):
        for y in Y[:n_show]:
            ax.plot(MONTHS, y, color=PATH_BLUE, alpha=0.22, linewidth=0.9)

    # Figure 1: Fed funds rate paths
    fig, ax = plt.subplots(figsize=(9, 4.8))
    spaghetti(ax, r * 100)
    ax.plot([], [], color=PATH_BLUE, alpha=0.6, label="200 of the 100,000 paths")
    ax.plot(MONTHS, r.mean(axis=0) * 100, color="black", linewidth=2.5, label="Expected average rate (all 100,000 paths)")
    ax.plot(MONTHS, np.percentile(r, 95, axis=0) * 100, color="#d62728", linestyle="--", linewidth=2,
            label="Adverse scenario, 95th percentile (all 100,000 paths)")
    ax.set_title("Fed Rates Monte Carlo Simulation (CIR Stress Test Scenario)")
    ax.set_xlabel("Months (0 = December 2021)"); ax.set_ylabel("Fed Rate (%)")
    ax.set_xlim(0, 24); ax.set_ylim(bottom=0); ax.legend(loc="upper left")
    save(fig, "fig1_rate_paths.png")

    # Figure 2: 12-month NII and EVE distributions
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.8))
    nii12, nii0 = M["nii"][:, m], M["nii"][0, 0]
    hist_bars(a1, nii12, nii0)
    a1.axvline(nii0, color=DARKRED, linestyle="--", linewidth=2, label=f"Today's NII (${nii0:,.0f}M)")
    a1.axvline(np.percentile(nii12, 5), color="navy", linestyle=":", linewidth=2,
               label=f"NII 5th percentile (${np.percentile(nii12, 5):,.0f}M)")
    a1.set_title(f"NII Distribution at 12 Months (Probability below today's NII: {(nii12 < nii0).mean() * 100:.1f}%)")
    a1.set_xlabel("Annualised Net Interest Income ($ Millions)"); a1.legend(loc="upper left")
    eve12, eve0 = M["eve"][:, m] / 1000, M["eve"][0, 0] / 1000
    hist_bars(a2, eve12, 0)
    a2.axvline(0, color=DARKRED, linestyle="--", linewidth=2, label="Capital Insolvency (EVE = 0)")
    a2.axvline(eve0, color="black", linestyle=":", linewidth=2, label=f"Initial Equity (${eve0:.1f}B)")
    a2.set_title(f"EVE Distribution at 12 Months (Probability EVE <= 0: {(eve12 <= 0).mean() * 100:.1f}%)")
    a2.set_xlabel("Economic Value of Equity - EVE ($ Billions)"); a2.legend(loc="upper left")
    save(fig, "fig2_nii_eve_distributions.png")

    # Figure 3: EVE distribution, before and after
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    for ax, MM, name in ((axs[0], M, "Before: no action"), (axs[1], Mf, "After: full package")):
        x, e0 = MM["eve"][:, m] / 1000, MM["eve"][0, 0] / 1000
        hist_bars(ax, x, 0)
        ax.axvline(0, color=DARKRED, linestyle="--", linewidth=2, label="Capital Insolvency (EVE = 0)")
        ax.axvline(e0, color="black", linestyle=":", linewidth=2, label=f"Initial Equity (${e0:.1f}B)")
        ax.set_title(f"{name}\nEVE Distribution at 12 Months (Probability EVE <= 0: {(x <= 0).mean() * 100:.1f}%)")
        ax.set_xlabel("Economic Value of Equity - EVE ($ Billions)"); ax.legend(loc="upper left")
    save(fig, "fig3_eve_before_after.png")

    # Figure 4: NII paths, before and after
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, MM, name, notional in ((axs[0], M, "Before: no action", 0), (axs[1], Mf, "After: full package", 70)):
        Y = MM["nii"]
        for y in Y[:200]:
            ax.plot(MONTHS, y, color=RED if y[m] < y[0] else PATH_BLUE, alpha=0.25, linewidth=0.9)
        ax.plot(MONTHS, Y.mean(axis=0), color="black", linewidth=2.5, label="Expected average NII (all 100,000 paths)")
        ax.axhline(Y[0, 0], color=DARKRED, linestyle="--", linewidth=2, label=f"Starting NII (${Y[0, 0]:,.0f}M)")
        ax.set_title(f"{name}\nNII Spaghetti Plot (swap notional = ${notional}B)")
        ax.set_xlabel("Months (0 = December 2021)"); ax.set_ylabel("Annualised NII ($ Millions)")
        ax.set_xlim(0, 24); ax.legend(loc="lower right" if notional else "lower left")
    save(fig, "fig4_nii_before_after.png")

    # Figure 5: impact of the strategies at 12 months
    tier1 = bs.tier1
    deve_no = (M["eve"][:, m].mean() - M["eve"][0, 0]) / tier1 * 100
    deve_st = (Mf["eve"][:, m].mean() - Mf["eve"][0, 0]) / tier1 * 100
    panels = [("Mean NII, $M", M["nii"][:, m].mean(), Mf["nii"][:, m].mean(), None, "{:,.0f}", False),
              ("Mean change in EVE, % of Tier 1", deve_no, deve_st, -15, "{:+.0f}%", True),
              ("Mean LCR, %", M["lcr"][:, m].mean() * 100, Mf["lcr"][:, m].mean() * 100, 100, "{:.1f}%", True),
              ("Mean CET1, %", M["cet1"][:, m].mean() * 100, Mf["cet1"][:, m].mean() * 100, 7, "{:.2f}%", True)]
    limit_names = [None, "Basel IRRBB limit: -15%", "Basel III limit: 100%", "Basel III limit: 7%"]
    fig, axs = plt.subplots(1, 4, figsize=(13, 4.6))
    for ax, (title, v0, v1, lim, fmt, has_limit), ln in zip(axs, panels, limit_names):
        fails = [(v0 < lim) if has_limit else False, (v1 < lim) if has_limit else False]
        cols = [RED if f else (STEEL if not has_limit else NAVY) for f in fails]
        cols[1] = RED if fails[1] else NAVY
        ax.bar(["No action", "Strategy"], [v0, v1], color=cols, width=0.6)
        if lim is not None:
            ax.axhline(lim, color=RED, linestyle="--", linewidth=1.5, label=ln)
            ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.32), frameon=False, fontsize=9, labelcolor=RED)
        for xi, v in enumerate((v0, v1)):
            ax.annotate(fmt.format(v), (xi, v), xytext=(0, 5 if v >= 0 else -14), textcoords="offset points",
                        ha="center", fontweight="bold", color=NAVY)
        ax.axhline(0, color="#8d97a6", linewidth=1)
        ax.set_title(title); ax.grid(False)
        ax.spines[["top", "right"]].set_visible(False)
        top = max(v0, v1, lim if lim is not None else v0)
        bot = min(v0, v1, lim if lim is not None else v0, 0)
        ax.set_ylim(bot - (top - bot) * 0.12, top + (top - bot) * 0.18)
    fig.suptitle("Impact of the strategies: no action vs full package, t = 12m", x=0.01, ha="left", fontsize=11)
    save(fig, "fig5_impact_strategies.png")

    def groups(b):
        a, l = {}, {}
        for x in b.assets:
            k = ("Cash and liquid" if x["name"].startswith("Cash") else
                 "Residential mortgages" if x["name"].startswith("Single") else
                 "Securities" if x["name"].startswith("Securities") else
                 "Other real estate" if x["name"].startswith("Multifamily") else "Other loans and assets")
            a[k] = a.get(k, 0) + x["amount"] / 1000
        for x in b.liabilities:
            k = ("FHLB advances" if "FHLB" in x["name"] else "Deposits" if x["type"] == "dep" else "Other liabilities")
            l[k] = l.get(k, 0) + x["amount"] / 1000
        l["Equity"] = b.equity / 1000
        return a, l

    (a0, l0), (a1_, l1_) = groups(bs), groups(full)
    a_cols = {"Cash and liquid": RED, "Residential mortgages": NAVY, "Securities": MIST,
              "Other real estate": STEEL, "Other loans and assets": SLATE}
    l_cols = {"FHLB advances": RED, "Equity": SLATE, "Deposits": NAVY, "Other liabilities": MIST}
    fig = plt.figure(figsize=(11, 5.6))
    gs = fig.add_gridspec(2, 4, height_ratios=[3, 1.3])
    for i, (d_, cols, tot, ttl) in enumerate(((a0, a_cols, bs.total_assets, "Assets: before"),
                                              (a1_, a_cols, full.total_assets, "Assets: after"),
                                              (l0, l_cols, bs.total_assets, "Liabilities and equity: before"),
                                              (l1_, l_cols, full.total_assets, "Liabilities and equity: after"))):
        ax = fig.add_subplot(gs[0, i])
        vals = [d_[k] for k in cols]
        ax.pie(vals, colors=list(cols.values()), startangle=90, counterclock=False,
               wedgeprops=dict(width=0.38, edgecolor="white"), pctdistance=0.81,
               autopct=lambda q: f"{q:.0f}%" if q >= 5 else "",
               textprops=dict(color="white", fontsize=9, fontweight="bold"))
        ax.text(0, 0, f"${tot / 1000:,.1f}B", ha="center", va="center", fontsize=11, fontweight="bold", color=INK)
        ax.set_title(ttl, fontsize=10)
        ax.grid(False)
    for j, (d0, d1, cols) in enumerate(((a0, a1_, a_cols), (l0, l1_, l_cols))):
        axl = fig.add_subplot(gs[1, 2 * j:2 * j + 2]); axl.axis("off")
        handles = [Patch(color=c, label=f"{k}   {d0[k]:.2f} -> {d1[k]:.2f}") for k, c in cols.items()]
        axl.legend(handles=handles, loc="upper left", fontsize=9, title="$bn, before -> after", title_fontsize=9)
    save(fig, "fig6_balance_sheet.png")

    print("\nDone. Tables in results/, charts in figures/.")
