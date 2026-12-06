"""
First Republic Bank - interest rate risk Monte Carlo.

Simulates 100,000 paths of the Fed funds rate (CIR model), revalues the
31/12/2021 balance sheet on every path, and reports NII, EVE, CET1 and LCR.
Also compares five balance-sheet strategies on the same paths.

Dollar amounts are read from data/*.xlsx (First Republic's public filings).
Everything about how the balance sheet reacts to rates - durations, deposit
betas, run-off speeds - is a modelling assumption, tagged [ASSUMPTION] below.

Run:   python code/main.py
Writes tables to results/ and charts to figures/.
"""
from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parent.parent   # repo root (this file lives in code/)
DATA_DIR = Path(os.environ.get("FRB_DATA_DIR", ROOT / "data"))
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
RESULTS_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

HORIZONS = [6, 12, 18, 24]   # months at which we print a summary row


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


# =============================================================================
# 1. DATA - read First Republic's 31/12/2021 figures from data/*.xlsx
# =============================================================================
# Values are looked up by row label + column header, not by a fixed cell
# ("B7"), so it survives a row being inserted in the sheet. Each value is
# logged with its exact file/sheet/cell, for the audit trail in results/01_data.md.

BS, IS, DEP, CAP = "Balance_Sheets.xlsx", "Income_Statement.xlsx", "Deposits_and_Funding.xlsx", "Regulatory_Capital.xlsx"


class ExcelData:
    def __init__(self, folder: Path = DATA_DIR):
        self.folder = Path(folder)
        self._sheets = {}
        self.v: dict[str, float] = {}        # key -> value, e.g. v["total_assets"]
        self.source: list[tuple] = []        # (key, value, file, sheet, cell)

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
    # assets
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
    # liabilities and equity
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
    # income statement
    inc = lambda k, row, col="Q4 2021": d.read(k, IS, "Income Statement", row, col, 4)
    inc("int_income_q4", "Total interest income")
    inc("int_exp_deposits_q4", "Deposits")
    inc("int_exp_borrowings_q4", "Borrowings")
    inc("net_income_q4", "NET INCOME")
    inc("pref_div_q4", "Dividends on preferred stock")
    inc("pretax_income_fy22", "Income before income taxes", "FY 2022")
    inc("tax_fy22", "Provision for income taxes", "FY 2022")
    # insured / uninsured deposits - the split that mattered in the March 2023 run
    dp = lambda k, row: d.read(k, DEP, "Deposits and Funding", row, "31 Dec 2021", 5)
    dp("dep_total_call", "Total deposits")
    dp("dep_uninsured", "Estimated uninsured deposits")
    # regulatory capital
    cp = lambda k, row: d.read(k, CAP, "Regulatory Capital", row, "31 Dec 2021", 4)
    cp("cet1", "Common Equity Tier 1 capital")
    cp("tier1", "Tier 1 capital")
    cp("rwa", "Risk-weighted assets (RWA)")
    return d


def reconcile(d: ExcelData) -> list[str]:
    """Check that the pieces read above add up to the reported totals."""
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


# =============================================================================
# 2. RATES - Fed funds rate, Cox-Ingersoll-Ross (CIR) model
# =============================================================================
#   dr = a(b - r) dt + sigma * sqrt(r) dW
# r is pulled toward the long-run level b, with shocks scaled by sqrt(r) so
# the rate can't go negative. Simulated with an Euler scheme, full truncation
# (clip r at 0 before taking its square root).
@dataclass
class RateParams:
    r0: float = 0.0025       # Fed funds rate, end-2021 = 0.25%   [DATA]
    a: float = 1.8           # mean-reversion speed               [ASSUMPTION]
    b: float = 0.0425        # long-run level = 4.25%             [ASSUMPTION]
    sigma: float = 0.08      # volatility                         [ASSUMPTION]
    months: int = 24
    n: int = 100_000         # number of Monte Carlo paths
    seed: int = 42


SCENARIO_BASE = RateParams(a=0.5)    # slow normalisation, 12m mean ~1.8%
SCENARIO_HIKE = RateParams(a=1.8)    # hiking cycle, 12m mean ~3.6% - used below


def simulate_cir(p: RateParams, antithetic: bool = True, substeps: int = 4) -> np.ndarray:
    """Returns an (n x months+1) matrix of rates; column 0 is today's rate.

    substeps: Euler steps per month (more = finer discretisation).
    antithetic: pair each path's shocks z with their mirror -z, which cancels
    some of the sampling noise in the mean without simulating more paths.
    """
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
    """Closed-form CIR mean, used to validate the simulation above."""
    return p.b + (p.r0 - p.b) * np.exp(-p.a * np.asarray(t_years))


def cir_variance(p: RateParams, t_years):
    """Closed-form CIR variance, same purpose as cir_mean."""
    e = np.exp(-p.a * np.asarray(t_years))
    return (p.r0 * p.sigma**2 / p.a * (e - e**2)
            + p.b * p.sigma**2 / (2 * p.a) * (1 - e) ** 2)


# =============================================================================
# 3. BALANCE SHEET - First Republic at 31/12/2021
# =============================================================================
@dataclass
class ModelParams:
    """How the balance sheet reacts to rates. Dollar figures are data; these are assumptions."""
    rho: float = 0.8              # long yields move 0.8x the Fed rate          [ASSUMPTION]
    k_deposits: float = 0.25      # deposit repricing speed, per month         [ASSUMPTION]
    migration: float = 0.05       # NIB -> paying accounts, per 1pp of hikes   [ASSUMPTION]
    tax: float = 0.22             # tax rate                        [DATA: FY2022 tax / pre-tax income]
    ni0: float = 1600.0           # starting annual net income      [DATA: Q4 2021 x 4]
    pref_div: float = 128.0       # preferred dividends             [DATA: Q4 2021 x 4]
    payout: float = 0.25          # share of earnings paid out, not retained   [ASSUMPTION]
    f0: float = 0.25              # 30-day run-off, uninsured deposits, today  [ASSUMPTION]
    k_run: float = 0.05           # extra run-off per 1pp of hikes             [ASSUMPTION]
    f_max: float = 0.80           # cap on 30-day uninsured run-off            [ASSUMPTION]
    f_insured: float = 0.05       # 30-day run-off, insured deposits           [ASSUMPTION]
    haircut_sec: float = 0.85     # securities as % of value in HQLA           [ASSUMPTION]


@dataclass
class BalanceSheet:
    """Each asset/liability is a dict with `amount` ($M) and a `type`:
    var = reprices with the Fed rate immediately, fix = never reprices,
    dep = deposit, reprices slowly (see nii()), nr = no rate exposure.
    `D` is duration in years (see eve())."""
    assets: list
    liabilities: list
    uninsured_share: float
    cet1: float
    tier1: float
    rwa: float
    y_fix: float
    swap_notional: float = 0.0     # $M notional, pay-fixed swap (0 = no hedge)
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
    """`amount` is data; `type`, `D` and `spread` are assumptions about rate behaviour."""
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
    # deposit beta: pass-through of a 1pp Fed hike into the deposit rate. c0 is
    # calibrated so the total deposit cost matches Q4 2021.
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
    # fixed-rate yield: whatever makes total interest income match Q4 2021
    var_income = sum(x["amount"] * (r0 + x.get("spread", 0.0)) for x in assets if x["type"] == "var")
    fixed = sum(x["amount"] for x in assets if x["type"] == "fix")
    y_fix = (int_income_0 - var_income) / fixed
    return BalanceSheet(assets, liabilities, uninsured_share=v["dep_uninsured"] / v["dep_total_call"],
                        cet1=v["cet1"], tier1=v["tier1"], rwa=v["rwa"], y_fix=y_fix)


# =============================================================================
# 4. METRICS - NII, EVE, CET1, LCR on a batch of rate paths
# =============================================================================
def _lagged_rate(r: np.ndarray, k: float) -> np.ndarray:
    """Exponential lag: deposit rates catch up to r at speed k per month."""
    rs = np.empty_like(r)
    rs[:, 0] = r[:, 0]
    for t in range(1, r.shape[1]):
        rs[:, t] = rs[:, t - 1] + k * (r[:, t] - rs[:, t - 1])
    return rs


def nii(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """Annualised net interest income ($M). Floating assets reprice with r;
    fixed assets keep their old yield; deposits reprice slowly via beta + lag."""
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
    # non-interest-bearing balances migrate into paying accounts as hikes continue
    share = np.clip(par.migration * (rs - r0) * 100, 0.0, 0.5)
    expense = expense + nib * share * np.maximum(0.0009 + 0.5 * (rs - r0), 0.0)
    swap = bs.swap_notional * (r - bs.swap_rate)        # pay-fixed swap: receive floating, pay fixed
    return income - expense + swap


def long_rate_shock(r: np.ndarray, par: ModelParams) -> np.ndarray:
    """Long yields move rho times the short-rate move (parallel shift)."""
    return par.rho * (r - r[:, [0]])


def eve(dy: np.ndarray, bs: BalanceSheet) -> np.ndarray:
    """Economic value of equity: PV(assets) - PV(liabilities), duration-based
    revaluation (amount * exp(-D*dy), the standard Basel IRRBB approximation).
    At dy=0, EVE equals book equity."""
    A = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.assets)
    L = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.liabilities)
    S = bs.swap_notional * (1 - np.exp(-bs.swap_duration * dy))
    return A - L + S


def dv01(bs: BalanceSheet) -> float:
    """Change in EVE for a 1bp rate move: central-difference bump."""
    h = 0.0001
    return float((eve(np.array(h), bs) - eve(np.array(-h), bs)) / 2)


def cet1_ratio(nii_ann: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """CET1 / RWA. Capital grows with retained earnings; unrealised losses on
    loans and HTM securities are not deducted (US accounting rules at the time),
    so this ratio can stay healthy while EVE is falling."""
    ni_path = par.ni0 + (nii_ann - nii_ann[:, [0]]) * (1 - par.tax)
    retained = np.maximum(ni_path - par.pref_div, 0.0) * (1 - par.payout) / 12
    cumulative = np.cumsum(retained[:, 1:], axis=1)
    cet1_path = bs.cet1 + np.hstack([np.zeros((nii_ann.shape[0], 1)), cumulative])
    return cet1_path / bs.rwa


def lcr(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """HQLA / 30-day net outflows. Securities marked at market value;
    uninsured deposits run off faster as rates rise."""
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


# =============================================================================
# 5. STRATEGIES - five balance-sheet actions, tested on the same rate paths
# =============================================================================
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
        # sell $30bn of mortgages for cash [ASSUMPTION: at par - a real 2022 sale would be below par]
        _find(b.assets, "Single-family")["amount"] -= 30000
        _find(b.assets, "Cash")["amount"] += 30000
    if 2 in levers:
        # $70bn notional pay-fixed swap, 2% fixed, 7y [ASSUMPTION: terms]
        b.swap_notional = 70000
    if 3 in levers:
        # move $30bn from uninsured money-market into insured term deposits [ASSUMPTION: 1% cost, locked]
        uninsured = b.uninsured_share * b.deposits
        b.uninsured_share = (uninsured - 30000) / b.deposits
        mm = [_find(b.liabilities, "Money market checking"), _find(b.liabilities, "Money market savings")]
        total = sum(x["amount"] for x in mm)
        for x in mm:
            x["amount"] -= 30000 * x["amount"] / total
        b.liabilities.append(dict(name="Term deposits (lever 3)", amount=30000, type="dep",
                                  D=1.5, beta=0.0, c0=0.01))
    if 4 in levers:
        # +$15bn new FHLB advances, held as cash [ASSUMPTION: 2% cost]
        b.liabilities.append(dict(name="New FHLB advances (lever 4)", amount=15000, type="fix", D=1.0, cost=0.02))
        _find(b.assets, "Cash")["amount"] += 15000
    if 5 in levers:
        # +$2.1bn new common equity
        _find(b.assets, "Cash")["amount"] += 2100
        b.cet1 += 2100
    return b


# =============================================================================
# 6. RUN - write the tables in results/ and the charts in figures/
# =============================================================================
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
    basel_limit = M["eve"][0, 0] - 0.15 * bs.tier1       # Basel IRRBB outlier threshold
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
    BLUE, BLUE_LIGHT, INK, INK_2, GRID = "#257de0", "#a8cbf3", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": INK_2, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
        "grid.color": GRID, "grid.linewidth": 0.8, "legend.frameon": False, "figure.dpi": 100,
    })
    MONTHS = np.arange(25)

    def fan(ax, x, series, color=BLUE, label="mean"):
        p5, p25, p75, p95 = np.percentile(series, [5, 25, 75, 95], axis=0)
        ax.fill_between(x, p5, p95, color=color, alpha=0.15, linewidth=0, label="5th-95th pct")
        ax.fill_between(x, p25, p75, color=color, alpha=0.30, linewidth=0, label="25th-75th pct")
        ax.plot(x, series.mean(axis=0), color=color, linewidth=2, label=label)

    def threshold(ax, y, text):
        ax.axhline(y, color=INK, linestyle="--", linewidth=1)
        ax.annotate(text, xy=(24, y), xytext=(0, 4), textcoords="offset points", ha="right", fontsize=9, color=INK)

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / name, dpi=200, bbox_inches="tight")
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(MONTHS, r[:5].T * 100, color="#b0b0b0", linewidth=0.8)
    ax.plot([], [], color="#b0b0b0", linewidth=0.8, label="five sample paths")
    fan(ax, MONTHS, r * 100, label="simulated mean")
    ax.plot(MONTHS, cir_mean(SCENARIO_HIKE, MONTHS / 12) * 100, color=INK, linestyle=":", linewidth=1.5,
            label="exact CIR mean")
    ax.set_title("100,000 Monte Carlo paths of the Fed funds rate (CIR)")
    ax.set_xlabel("months from December 2021"); ax.set_ylabel("Fed funds rate (%)")
    ax.set_xlim(0, 24); ax.legend(loc="upper left", fontsize=9)
    save(fig, "fig1_rate_paths.png")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    fan(a1, MONTHS, M["nii"] / 1000)
    a1.set_title("Net interest income: stable"); a1.set_ylabel("annualised NII ($bn)"); a1.set_ylim(0, 8)
    a1.legend(loc="lower left", fontsize=9)
    fan(a2, MONTHS, M["eve"] / 1000)
    threshold(a2, basel_limit / 1000, "Basel IRRBB outlier threshold")
    threshold(a2, 0, "equity wiped out")
    a2.set_title("Economic value of equity: collapses"); a2.set_ylabel("EVE ($bn)")
    for a in (a1, a2):
        a.set_xlabel("months"); a.set_xlim(0, 24)
    save(fig, "fig2_nii_vs_eve.png")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    fan(a1, MONTHS, M["cet1"] * 100)
    threshold(a1, 7, "Basel III minimum 7%")
    a1.set_ylim(0, 14); a1.set_title("CET1 ratio: looks safe"); a1.set_ylabel("CET1 / RWA (%)")
    a1.legend(loc="lower left", fontsize=9)
    fan(a2, MONTHS, M["lcr"] * 100)
    threshold(a2, 100, "Basel III minimum 100%")
    a2.set_ylim(0, 130); a2.set_title("Liquidity coverage ratio: breached"); a2.set_ylabel("LCR (%)")
    for a in (a1, a2):
        a.set_xlabel("months"); a.set_xlim(0, 24)
    save(fig, "fig3_cet1_vs_lcr.png")

    p_eve, lcr_mean_ = [], []
    short_names = ["No action", "Securitisation", "Pay-fixed swap", "Deposit restructuring",
                   "FHLB liquidity", "Capital raise", "Full package"]
    for name, levers in cases:
        b2 = apply_strategy(bs, levers) if levers else bs
        Ms = compute_metrics(r, b2, par)
        p_eve.append((Ms["eve"][:, m] <= 0).mean() * 100)
        lcr_mean_.append(Ms["lcr"][:, m].mean() * 100)
    names = short_names[::-1]
    colors = (["#b0b0b0"] + [BLUE_LIGHT] * 5 + [BLUE])[::-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, vals, title, thr in [(a1, p_eve[::-1], "Probability that equity is wiped out (%)", None),
                                 (a2, lcr_mean_[::-1], "Mean LCR (%), dashed line = 100% minimum", 100)]:
        ax.barh(names, vals, color=colors, height=0.65)
        for i, v in enumerate(vals):
            ax.text(v + max(vals) * 0.01, i, f"{v:.1f}%", va="center", fontsize=9, color=INK)
        if thr:
            ax.axvline(thr, color=INK, linestyle="--", linewidth=1)
        ax.set_title(title)
        ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
        ax.set_xlim(0, max(vals) * 1.15)
    fig.suptitle("Hedging strategies at 12 months, on the same 100,000 rate paths", x=0.01, ha="left",
                 fontsize=11, color=INK_2)
    save(fig, "fig4_strategies.png")

    print("\nDone. Tables in results/, charts in figures/.")
