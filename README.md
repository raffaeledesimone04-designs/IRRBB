# First Republic Bank: Interest Rate Risk and Balance Sheet Management

Monte Carlo framework that stress-tests First Republic Bank's balance sheet against the 2022–23 Fed hiking cycle and measures the impact on **earnings (NII), economic value (EVE), capital (CET1) and liquidity (LCR)**, then compares five hedging and balance-sheet strategies on the same simulated rate paths.

Python · NumPy · Monte Carlo · CIR short-rate model · IRRBB · Basel III

---

## Context

First Republic Bank failed on 1 May 2023 and was sold to JPMorgan Chase. It was the second-largest US bank failure ever. At the end of 2021 it looked like a very safe bank: low credit losses, wealthy clients, CET1 near 10%. Its weak point was the structure of the balance sheet: about $77bn of long-dated, fixed-rate jumbo mortgages, funded by deposits that could leave overnight, around three quarters of them uninsured. When the Fed raised rates from near zero to above 5%, those assets lost value while funding costs rose. After the collapse of Silicon Valley Bank in March 2023, depositors ran.

## Objective

Starting from the **31 December 2021** balance sheet, before the first hike, the project asks:

1. How exposed was the bank to rising rates, measured by duration gap and DV01?
2. Across many possible rate paths, what happens to NII, EVE, CET1 and LCR?
3. Would the Basel metrics have sent a warning in time?
4. Which management actions (securitisation, interest rate swaps, deposit restructuring, liquidity enhancement, capital raising) would have closed the gap?

## Data and assumptions

**Data (public, in `data/`).** Figures come from First Republic's public filings (10-K 2021/2022, FFIEC Call Reports) and are compiled into four workbooks: balance sheet, income statement, insured/uninsured deposits and regulatory capital. Every input is read by row label and column header, logged with its source cell (`results/01_data.md`) and reconciled (assets = liabilities + equity, deposit lines = total deposits).

| Input (31/12/2021) | Value |
|---|---|
| Total assets | $181,087M |
| Total deposits | $156,321M (74.7% uninsured) |
| Shareholders' equity | $15,898M |
| CET1 / Tier 1 / RWA | $12,045M / $15,678M / $124,820M |

**Modelling assumptions.** These are my own choices. All of them are declared and editable in `src/bank_model.py`.
- Rates: CIR with r0 = 0.25%, long-run level b = 4.25%, σ = 8%, 24 monthly steps, 100,000 paths. Main scenario a = 1.8 (hiking cycle, 12-month mean ≈ 3.6%); the alternative a = 0.5 is a slow normalisation.
- Durations by balance-sheet line (asset duration ≈ 7.1y, liabilities ≈ 0.7y); fixed-rate yield calibrated to Q4 2021 interest income.
- Deposit betas from 0 to 0.9, a 25%/month repricing lag, and migration out of non-interest-bearing deposits as rates rise.
- Long yields move 0.8× the policy rate (parallel shift).
- 30-day run-off: uninsured deposits 25% plus 5 pp per 1 pp of hikes (cap 80%); insured deposits 5%. Securities enter HQLA at 85% of market value.
- Payout 25% of earnings after preferred dividends. Tax rate, net income and preferred dividends come from the data.

## Methodology

```
data/ ──► balance sheet ──► CIR rate paths (Monte Carlo) ──► metrics on every path ──► distributions ──► strategies
```

1. **Rate simulation.** Euler scheme with full truncation for the CIR process, `r_{t+dt} = r + a(b − r)dt + σ√(r dt)·z`, with antithetic variates. The engine is checked against the **exact CIR mean and variance**: with 12 sub-steps per month the simulated 12-month mean is 3.596% against an exact 3.589%. Antithetic variates cut the standard error of the estimate by about 8.5×.
2. **Sensitivity.** Duration gap and **DV01** by central-difference bump (±1 bp) of EVE, the balance-sheet equivalent of an option Delta.
3. **Metrics on each path:**
   - **NII**: floating assets reprice immediately, fixed assets do not, deposits reprice with betas and a lag.
   - **EVE**: PV(assets) − PV(liabilities) with duration-based revaluation, `amount · e^(−D·Δy)`. Basel IRRBB outlier test: an EVE loss above 15% of Tier 1.
   - **CET1**: grows with retained earnings. Unrealised losses on loans and HTM securities are *not* deducted, as under US rules for the bank at the time.
   - **LCR**: HQLA at market value over 30-day outflows that grow with rate hikes.
4. **Strategies** are evaluated with **common random numbers**: the same 100,000 rate paths for every case, so differences come from the strategy and not from noise.

## Key results (hiking scenario, 100,000 paths)

**Starting point:** duration gap **6.36 years**, DV01 **−$116M per bp**, which means about −$11.6bn of EVE per +100 bp. NII is $4,480M, EVE $15,898M, CET1 9.65% and LCR 111.7%.

**1. Earnings hold, value does not.** At 12 months mean NII is $4,630M, still above today, but mean EVE is **−$11.1bn**. Equity is wiped out in **99%** of scenarios, and the Basel IRRBB outlier test is breached in 100% of scenarios at every horizon.

![NII and EVE distributions at 12 months](figures/fig3_nii_eve_distributions.png)

| Horizon | Mean Fed | Mean NII ($M) | Mean EVE ($M) | P(EVE ≤ 0) | Mean CET1 | Mean LCR | P(LCR < 100%) |
|---|---|---|---|---|---|---|---|
| 6 months | 2.65% | 4,844 | −4,208 | 85.0% | 10.17% | 70.6% | 100.0% |
| 12 months | 3.61% | 4,630 | −11,117 | 99.0% | 10.67% | 60.8% | 100.0% |
| 24 months | 4.15% | 4,379 | −14,730 | 99.8% | 11.55% | 56.3% | 100.0% |

**2. The accounting illusion.** CET1 rises from 9.65% to about 10.7% and never falls below the 7% minimum. Over the same paths the LCR falls below 100% in every scenario. Regulatory capital did not reveal the risk; liquidity and EVE did.

![CET1 and LCR at 12 months](figures/fig4_cet1_lcr.png)

## Hedging and balance-sheet strategies compared (12 months, same paths)

| Strategy | Mean NII ($M) | Mean EVE ($M) | P(EVE ≤ 0) | Mean CET1 | Mean LCR | P(LCR < 100%) | DV01 ($M/bp) |
|---|---|---|---|---|---|---|---|
| No action | 4,630 | −11,117 | 99.0% | 10.67% | 60.8% | 100.0% | −116 |
| 1. Mortgage securitisation ($30bn) | 4,823 | −3,482 | 82.5% | 10.99% | 120.3% | 3.8% | −83 |
| 2. Pay-fixed IRS ($70bn, 2%, 7y) | 5,758 | 844 | 37.1% | 11.42% | 60.8% | 100.0% | −67 |
| 3. Deposit restructuring ($30bn) | 4,787 | −10,133 | 98.6% | 10.78% | 77.7% | 99.5% | −113 |
| 4. FHLB liquidity enhancement (+$15bn) | 4,871 | −10,719 | 98.9% | 10.83% | 90.6% | 84.4% | −115 |
| 5. Capital raise (+$2.1bn) | 4,706 | −9,017 | 96.7% | 12.37% | 65.0% | 100.0% | −116 |
| **Full package (1–5)** | **6,425** | **11,961** | **0.0%** | **13.72%** | **197.0%** | **0.0%** | **−29** |

No single lever is enough. Securitisation is the only one that repairs liquidity on its own, the swap is the main fix for economic value, and the equity raise is what lifts capital. Combined, they bring P(EVE ≤ 0) from 99.0% to 0.0%, lift the LCR from 61% to 197%, and cut DV01 by about 75%.

![EVE before and after the strategies](figures/fig5_eve_before_after.png)

Further charts: CIR rate paths (`fig1`), DV01 by balance-sheet line (`fig2`), and no action vs full package across the four metrics (`fig6`).

## Limitations

- **Static balance sheet**: no growth, no prepayments or mortgage extension, constant RWA, no credit losses.
- **Single risk factor**: a parallel shift of long yields (0.8× the policy rate). There are no curve twists, basis risk or spread moves.
- **Rate-driven run-off**: deposit outflows depend only on rates. There is no contagion or confidence shock, which is what actually triggered the March 2023 run.
- **Scenario calibration**: the hiking scenario is calibrated to a 12-month mean of about 3.6%, not fitted to market forward curves.
- **Durations and betas** are assumptions, not bank-reported figures.
- **Frictionless strategies**: mortgages are sold at par, the swap is priced at 2%, and there are no execution costs or market-impact effects. In 2022 the mortgages would have sold below par.

The results show how the bank's structure responds to rates. They are not a forecast or a replication of reported figures.

## How to run

```bash
git clone https://github.com/<your-username>/first-republic-irr-monte-carlo.git
cd first-republic-irr-monte-carlo
pip install -r requirements.txt
python run_all.py
```

`run_all.py` runs the six steps in order (about 20 seconds), writing tables to `results/` and charts to `figures/`. Each step can also be run on its own, e.g. `python scripts/04_nii_eve.py`. To change an assumption, edit `RateParams`, `ModelParams` or `base_balance_sheet()` in `src/bank_model.py`. To point to other data files, set `FRB_DATA_DIR`.

## Project structure

```text
first-republic-irr-monte-carlo
├── data/                          # Public data compiled from 10-K and Call Reports
│   ├── Balance_Sheets.xlsx
│   ├── Income_Statement.xlsx
│   ├── Deposits_and_Funding.xlsx
│   └── Regulatory_Capital.xlsx
├── src/                           # Model engine
│   ├── data_loader.py             # reads and reconciles the Excel inputs
│   └── bank_model.py              # CIR simulation, balance sheet, NII/EVE/CET1/LCR, strategies
├── scripts/                       # Analysis pipeline
│   ├── 01_data_check.py           # data → reconciliation
│   ├── 02_rate_simulation.py      # CIR paths + validation vs exact moments
│   ├── 03_duration_dv01.py        # duration gap and DV01
│   ├── 04_nii_eve.py              # NII and EVE distributions, IRRBB test
│   ├── 05_capital_liquidity.py    # CET1 and LCR
│   └── 06_hedging_strategies.py   # five levers vs no action
├── results/                       # Markdown tables produced by the scripts
├── figures/                       # Charts produced by the scripts
├── run_all.py
├── requirements.txt
├── LICENSE
└── README.md
```

## Credits

The Monte Carlo design (path generation, antithetic variates, bump-and-reprice sensitivities, validation against a closed form) follows the structure of the option pricer [monte-carlo-cpp-option-pricer](https://github.com/marco-chiovaro/monte-carlo-cpp-option-pricer) by Marco Chiovaro, here applied to a bank balance sheet.

## Author

**Raffaele De Simone**, M.Sc. in Finance, Sapienza University of Rome.
Developed for the course *International Banking and Capital Markets*.
