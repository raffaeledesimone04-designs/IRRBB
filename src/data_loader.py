"""
Data loader: reads First Republic Bank's figures from the Excel files in data/.

Every number is looked up by ROW LABEL and COLUMN HEADER (not by a fixed cell such as
"B7"), so the code still works if a row is inserted. For each value we keep track of
the file, sheet and cell it came from, so every input can be checked by hand
(see scripts/01_data_check.py).

All amounts are in $ millions. Sources: First Republic's public filings
(10-K 2021/2022, FFIEC Call Reports), compiled into the four workbooks in data/.
"""
from __future__ import annotations

import os
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("FRB_DATA_DIR", ROOT / "data"))

BS = "Balance_Sheets.xlsx"
IS = "Income_Statement.xlsx"
DEP = "Deposits_and_Funding.xlsx"
CAP = "Regulatory_Capital.xlsx"


class Data:
    def __init__(self, folder: Path = DATA_DIR):
        self.folder = Path(folder)
        self._sheets = {}
        self.v: dict[str, float] = {}       # key -> value
        self.source: list[tuple] = []       # (key, value, file, sheet, cell)

    def _sheet(self, file: str, sheet: str):
        if (file, sheet) not in self._sheets:
            path = self.folder / file
            if not path.exists():
                raise FileNotFoundError(f"Missing {path}. Put the Excel files in data/ "
                                        f"or set the FRB_DATA_DIR environment variable.")
            self._sheets[(file, sheet)] = openpyxl.load_workbook(path, data_only=True)[sheet]
        return self._sheets[(file, sheet)]

    def read(self, key: str, file: str, sheet: str, row: str, column: str, header_row: int) -> float:
        """Value in the row labelled `row` and the column whose header is `column`."""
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


def load(folder: Path = DATA_DIR) -> Data:
    d = Data(folder)
    bs = lambda k, row: d.read(k, BS, "BS 31 Dec 2021", row, "31 Dec 2021", 4)
    # --- assets ---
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
    # --- liabilities and equity ---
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
    # --- income statement ---
    inc = lambda k, row, col="Q4 2021": d.read(k, IS, "Income Statement", row, col, 4)
    inc("int_income_q4", "Total interest income")
    inc("int_exp_deposits_q4", "Deposits")
    inc("int_exp_borrowings_q4", "Borrowings")
    inc("net_income_q4", "NET INCOME")
    inc("pref_div_q4", "Dividends on preferred stock")
    inc("pretax_income_fy22", "Income before income taxes", "FY 2022")
    inc("tax_fy22", "Provision for income taxes", "FY 2022")
    # --- insured / uninsured deposits ---
    dp = lambda k, row: d.read(k, DEP, "Deposits and Funding", row, "31 Dec 2021", 5)
    dp("dep_total_call", "Total deposits")
    dp("dep_uninsured", "Estimated uninsured deposits")
    # --- regulatory capital ---
    cp = lambda k, row: d.read(k, CAP, "Regulatory Capital", row, "31 Dec 2021", 4)
    cp("cet1", "Common Equity Tier 1 capital")
    cp("tier1", "Tier 1 capital")
    cp("rwa", "Risk-weighted assets (RWA)")
    return d


def reconcile(d: Data) -> list[str]:
    """Reconciliation checks: the items read must add up to the totals in the workbooks."""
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
