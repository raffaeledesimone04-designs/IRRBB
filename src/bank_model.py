"""
Monte Carlo balance-sheet model of First Republic Bank (31 December 2021).

The engine follows the same recipe as a Monte Carlo option pricer:

    Option pricing                      Bank balance sheet
    z ~ N(0,1)                    ->    z ~ N(0,1)
    price path (GBM)              ->    Fed funds rate path (CIR)
    payoff of each path           ->    NII, EVE, CET1, LCR of each path
    discounted mean               ->    full distribution: mean, tail percentiles, probabilities
    antithetic variates (z, -z)   ->    same
    Delta (bump S0, reprice)      ->    DV01 (bump rates by 1 bp, revalue equity)
    Black-Scholes check           ->    exact mean and variance of the CIR process

Amounts in $ millions. Balance-sheet amounts come from data/ (see data_loader.py);
every modelling ASSUMPTION is declared below and can be changed.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass

import numpy as np

from data_loader import load

HORIZONS = [6, 12, 18, 24]          # months at which results are summarised


# ---------------------------------------------------------------------------
# 1. RATES: Cox-Ingersoll-Ross (CIR) short-rate model
# ---------------------------------------------------------------------------
#   dr = a (b - r) dt + sigma sqrt(r) dW
#   a = speed of mean reversion, b = long-run level.
# Euler step with full truncation:
#   r_next = r + a (b - r+) dt + sigma sqrt(r+ dt) z,   r+ = max(r, 0)
@dataclass
class RateParams:
    r0: float = 0.0025       # Fed funds rate at end-2021 (0.25%)       [case assumption]
    a: float = 1.8           # mean-reversion speed                     [ASSUMPTION: 12m mean ~3.6%]
    b: float = 0.0425        # long-run level                           [case assumption]
    sigma: float = 0.08      # volatility                               [case assumption]
    months: int = 24         # monthly horizon
    n: int = 100_000         # simulated paths
    seed: int = 42


SCENARIO_BASE = RateParams(a=0.5)    # slow normalisation (12m mean ~1.8%)
SCENARIO_HIKE = RateParams(a=1.8)    # hiking cycle (12m mean ~3.6%) - main scenario


def simulate_cir(p: RateParams, antithetic: bool = True, substeps: int = 4) -> np.ndarray:
    """Return an n x (months+1) matrix of rates; column 0 is today's rate.
    `substeps` = Euler steps inside each month (more steps -> smaller discretisation bias)."""
    rng = np.random.default_rng(p.seed)
    dt = 1 / 12 / substeps
    steps = p.months * substeps
    if antithetic:                                    # variance reduction: z and -z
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
    """Exact CIR mean, used to validate the simulation (the 'Black-Scholes check')."""
    return p.b + (p.r0 - p.b) * np.exp(-p.a * np.asarray(t_years))


def cir_variance(p: RateParams, t_years):
    e = np.exp(-p.a * np.asarray(t_years))
    return (p.r0 * p.sigma**2 / p.a * (e - e**2)
            + p.b * p.sigma**2 / (2 * p.a) * (1 - e) ** 2)


# ---------------------------------------------------------------------------
# 2. MODEL ASSUMPTIONS (all editable)
# ---------------------------------------------------------------------------
@dataclass
class ModelParams:
    rho: float = 0.8              # long yields move 0.8 x the change in the policy rate
    k_deposits: float = 0.25      # deposit rates catch up with the Fed rate with a lag (25%/month)
    migration: float = 0.05       # share of non-interest-bearing deposits migrating per 1pp of hikes
    tax: float = 0.22             # tax rate          [DATA: FY2022 tax / pre-tax income]
    ni0: float = 1600.0           # annual net income [DATA: Q4 2021 x 4]
    pref_div: float = 128.0       # preferred div.    [DATA: Q4 2021 x 4]
    payout: float = 0.25          # payout of earnings after preferred dividends
    f0: float = 0.25              # 30-day run-off of uninsured deposits today
    k_run: float = 0.05           # extra run-off per 1pp of rate hikes
    f_max: float = 0.80           # cap on uninsured run-off
    f_insured: float = 0.05       # 30-day run-off of insured deposits
    haircut_sec: float = 0.85     # securities weight in HQLA (Level 2A)


_DATA = None


def data():
    """Read the Excel files once."""
    global _DATA
    if _DATA is None:
        _DATA = load()
    return _DATA


def model_params() -> ModelParams:
    """Model assumptions, with the three income-statement inputs taken from data."""
    v = data().v
    return ModelParams(tax=v["tax_fy22"] / v["pretax_income_fy22"],
                       ni0=v["net_income_q4"] * 4, pref_div=v["pref_div_q4"] * 4)


# ---------------------------------------------------------------------------
# 3. BALANCE SHEET AT 31/12/2021
# ---------------------------------------------------------------------------
# type "var" = reprices immediately with the Fed rate (earns rate + spread)
# type "fix" = fixed rate (earns y_fix, calibrated on Q4 2021 interest income)
# type "nr"  = not rate-sensitive
# type "dep" = deposit (repriced slowly through a beta)
# D = duration in years [ASSUMPTION, chosen so that asset duration is ~7.0y, liabilities ~0.7y]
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


def base_balance_sheet() -> BalanceSheet:
    v = data().v
    r0 = RateParams().r0
    int_income_0 = v["int_income_q4"] * 4               # annualised Q4 2021 interest income
    int_exp_dep_0 = v["int_exp_deposits_q4"] * 4
    int_exp_borr_0 = v["int_exp_borrowings_q4"] * 4
    # amounts are DATA; type, duration D and spread are ASSUMPTIONS
    var_loans = (v["heloc"] + v["sf_construction"] + v["capital_call"] + v["other_business"] + v["ppp"]
                 + v["stock_secured"] + v["other_secured"] + v["unsecured"])
    assets = [
        dict(name="Cash and equivalents", amount=v["cash"], type="var", D=0.0, spread=0.0, hqla=1.0),
        dict(name="Securities (AFS + HTM + equity)", amount=v["afs"] + v["htm"] + v["equity_sec"],
             type="fix", D=8.0, hqla="securities"),
        dict(name="Single-family mortgages", amount=v["single_family"], type="fix", D=11.0),
        dict(name="Multifamily and CRE", amount=v["multifamily"] + v["cre"] + v["mf_construction"], type="fix", D=7.0),
        dict(name="Tax-exempt loans", amount=v["tax_exempt"], type="fix", D=8.0),
        dict(name="Floating-rate loans", amount=var_loans, type="var", D=0.5, spread=0.0225),
        dict(name="Other assets (net of allowance)",
             amount=v["other_assets"] + v["allowance"] + v["life_insurance"] + v["tax_credit"]
             + v["premises"] + v["goodwill"], type="nr", D=0.0),
    ]
    c0 = int_exp_dep_0 / (v["dep_ib_checking"] + v["dep_money_market"] + v["dep_mm_savings"] + v["dep_cd"])
    cost_borr = int_exp_borr_0 / (v["fhlb"] + v["senior"] + v["subordinated"])
    liabilities = [
        dict(name="Noninterest-bearing checking", amount=v["dep_nib"], type="dep", D=0.9, beta=0.0, c0=0.0, nib=True),
        dict(name="Interest-bearing checking", amount=v["dep_ib_checking"], type="dep", D=0.5, beta=0.30, c0=c0),
        dict(name="Money market checking", amount=v["dep_money_market"], type="dep", D=0.25, beta=0.50, c0=c0),
        dict(name="Money market savings", amount=v["dep_mm_savings"], type="dep", D=0.25, beta=0.50, c0=c0),
        dict(name="Certificates of deposit", amount=v["dep_cd"], type="dep", D=1.0, beta=0.90, c0=c0),
        dict(name="Long-term FHLB advances", amount=v["fhlb"], type="fix", D=2.0, cost=cost_borr),
        dict(name="Senior notes", amount=v["senior"], type="fix", D=4.0, cost=cost_borr),
        dict(name="Subordinated notes", amount=v["subordinated"], type="fix", D=5.0, cost=cost_borr),
        dict(name="Other liabilities", amount=v["other_liabilities"], type="nr", D=0.0),
    ]
    # average yield on fixed-rate assets: the one that matches Q4 2021 interest income
    var_income = sum(x["amount"] * (r0 + x.get("spread", 0.0)) for x in assets if x["type"] == "var")
    fixed = sum(x["amount"] for x in assets if x["type"] == "fix")
    y_fix = (int_income_0 - var_income) / fixed
    return BalanceSheet(assets, liabilities, uninsured_share=v["dep_uninsured"] / v["dep_total_call"],
                        cet1=v["cet1"], tier1=v["tier1"], rwa=v["rwa"], y_fix=y_fix)


# ---------------------------------------------------------------------------
# 4. METRICS (the balance sheet's "payoffs")
# ---------------------------------------------------------------------------
def _lagged_rate(r: np.ndarray, k: float) -> np.ndarray:
    rs = np.empty_like(r)
    rs[:, 0] = r[:, 0]
    for t in range(1, r.shape[1]):
        rs[:, t] = rs[:, t - 1] + k * (r[:, t] - rs[:, t - 1])
    return rs


def nii(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """Annualised net interest income ($M) for each path and month.
    Floating assets reprice at once, fixed assets do not; deposits reprice slowly (beta, lag)."""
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
    share = np.clip(par.migration * (rs - r0) * 100, 0.0, 0.5)    # NIB deposits migrate to paying products
    expense = expense + nib * share * np.maximum(0.0009 + 0.5 * (rs - r0), 0.0)
    swap = bs.swap_notional * (r - bs.swap_rate)                    # pay-fixed: receive floating, pay fixed
    return income - expense + swap


def eve(dy: np.ndarray, bs: BalanceSheet) -> np.ndarray:
    """Economic Value of Equity = PV(assets) - PV(liabilities) (+ swap).
    Each position is worth amount * exp(-D * dy). At dy = 0, EVE = book equity."""
    A = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.assets)
    L = sum(x["amount"] * np.exp(-x["D"] * dy) for x in bs.liabilities)
    S = bs.swap_notional * (1 - np.exp(-bs.swap_duration * dy))
    return A - L + S


def long_rate_shock(r: np.ndarray, par: ModelParams) -> np.ndarray:
    return par.rho * (r - r[:, [0]])


def dv01(bs: BalanceSheet) -> float:
    """Change in EVE ($M) for +1 bp: central-difference bump, like an option Delta."""
    h = 0.0001
    return float((eve(np.array(h), bs) - eve(np.array(-h), bs)) / 2)


def cet1_ratio(nii_ann: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """CET1 / RWA. CET1 grows with retained earnings; unrealised losses on loans and HTM
    securities are NOT deducted (the 'accounting illusion')."""
    ni = par.ni0 + (nii_ann - nii_ann[:, [0]]) * (1 - par.tax)
    retained = np.maximum(ni - par.pref_div, 0.0) * (1 - par.payout) / 12
    cum = np.cumsum(retained[:, 1:], axis=1)
    cet1 = bs.cet1 + np.hstack([np.zeros((nii_ann.shape[0], 1)), cum])
    return cet1 / bs.rwa


def lcr(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> np.ndarray:
    """LCR = HQLA / 30-day net outflows. Securities count at market value; uninsured
    deposits run off faster as rates rise."""
    dy = long_rate_shock(r, par)
    hqla = 0.0
    for x in bs.assets:
        h = x.get("hqla")
        if h is None:
            continue
        w = par.haircut_sec if h == "securities" else h
        hqla = hqla + x["amount"] * w * np.exp(-x["D"] * dy)
    uninsured = bs.uninsured_share * bs.deposits
    insured = bs.deposits - uninsured
    f = np.clip(par.f0 + par.k_run * (r - r[:, [0]]) * 100, par.f0, par.f_max)
    outflows = f * uninsured + par.f_insured * insured
    return hqla / outflows


def metrics(r: np.ndarray, bs: BalanceSheet, par: ModelParams) -> dict:
    n = nii(r, bs, par)
    return dict(r=r, nii=n, eve=eve(long_rate_shock(r, par), bs),
                cet1=cet1_ratio(n, bs, par), lcr=lcr(r, bs, par))


# ---------------------------------------------------------------------------
# 5. MANAGEMENT LEVERS (hedging and balance-sheet optimisation)
# ---------------------------------------------------------------------------
LEVERS = {
    1: "Mortgage securitisation ($30bn)",
    2: "Pay-fixed interest rate swap ($70bn)",
    3: "Deposit restructuring ($30bn)",
    4: "FHLB liquidity enhancement (+$15bn)",
    5: "Capital raise (+$2.1bn)",
}


def _pos(items, name):
    return next(x for x in items if x["name"].startswith(name))


def apply_strategy(bs: BalanceSheet, levers=(1, 2, 3, 4, 5)) -> BalanceSheet:
    b = copy.deepcopy(bs)
    if 1 in levers:    # securitisation: sell $30bn of mortgages for cash [ASSUMPTION: sold at par]
        _pos(b.assets, "Single-family")["amount"] -= 30000
        _pos(b.assets, "Cash")["amount"] += 30000
    if 2 in levers:    # pay-fixed swap, $70bn notional [ASSUMPTION: 2% fixed, 7 years]
        b.swap_notional = 70000
    if 3 in levers:    # $30bn uninsured -> insured; $30bn money market -> term deposits
        uninsured = b.uninsured_share * b.deposits
        b.uninsured_share = (uninsured - 30000) / b.deposits
        mm = [_pos(b.liabilities, "Money market checking"), _pos(b.liabilities, "Money market savings")]
        tot = sum(x["amount"] for x in mm)
        for x in mm:
            x["amount"] -= 30000 * x["amount"] / tot
        b.liabilities.append(dict(name="Term deposits (lever 3)", amount=30000, type="dep",
                                  D=1.5, beta=0.0, c0=0.01))          # [ASSUMPTION: cost locked at 1%]
    if 4 in levers:    # new FHLB advances: +$15bn cash, fixed-rate debt [ASSUMPTION: 2%]
        b.liabilities.append(dict(name="New FHLB advances (lever 4)", amount=15000, type="fix", D=1.0, cost=0.02))
        _pos(b.assets, "Cash")["amount"] += 15000
    if 5 in levers:    # equity raise: +$2.1bn
        _pos(b.assets, "Cash")["amount"] += 2100
        b.cet1 += 2100
    return b


# ---------------------------------------------------------------------------
# 6. HELPERS
# ---------------------------------------------------------------------------
def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)
