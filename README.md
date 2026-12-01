# First Republic Bank: interest rate risk and balance sheet management

Raffaele De Simone · Sapienza University of Rome · M.Sc. in Finance, course *International Banking and Capital Markets*

---

First Republic Bank failed in May 2023. It was not brought down by bad loans: its balance sheet could not withstand rising interest rates. This repository rebuilds that risk with a Monte Carlo stress test.

Starting from the bank's balance sheet at **31 December 2021**, just before the Fed's first hike, I simulate **100,000 paths of the Fed funds rate** over 24 months with a Cox–Ingersoll–Ross (CIR) model. On every path I revalue the bank and measure the four numbers a risk manager and a supervisor would watch:

- **NII**: net interest income, the bank's earnings;
- **EVE**: economic value of equity, assets minus liabilities at market rates (Basel IRRBB);
- **CET1**: the regulatory capital ratio (Basel III);
- **LCR**: the liquidity coverage ratio, i.e. whether the bank can survive a 30-day deposit outflow (Basel III).

I then test five management actions (mortgage securitisation, a pay-fixed interest rate swap, deposit restructuring, FHLB liquidity and a capital raise) on the **same 100,000 paths**, so that every difference between them comes from the strategy and not from chance.

The balance sheet, income statement, deposit and capital data come from First Republic's public filings (10-K, FFIEC Call Reports).

## Charts

![Rate paths](figures/fig1_rate_paths.png)

The engine is validated against the closed-form CIR mean: 3.596% simulated vs 3.589% exact at 12 months. Antithetic variates cut the simulation error about 8.5 times.

![NII vs EVE](figures/fig2_nii_vs_eve.png)

**Earnings hold, value collapses.** With a duration gap of 6.4 years, every +1 bp costs the bank $116M of economic value. After 12 months NII is still above its starting level, but equity is wiped out in 99% of scenarios.

![CET1 vs LCR](figures/fig3_cet1_vs_lcr.png)

**The accounting illusion.** CET1 never sees the unrealised losses and keeps rising. The LCR falls below 100% in every scenario. Liquidity was what revealed the risk; capital was not.

![Strategies](figures/fig4_strategies.png)

**No single lever is enough.** The swap protects value, securitisation restores liquidity and the capital raise lifts CET1. Only the full package brings the probability of insolvency from 99% to 0%.

## Results

Hiking-cycle scenario, 100,000 paths. Amounts in $ millions.

### Table 1: the bank without action

| Horizon | Mean Fed rate | Mean NII | Mean EVE | P(EVE ≤ 0) | Mean CET1 | Mean LCR | P(LCR < 100%) |
|---|---|---|---|---|---|---|---|
| Start (Dec 2021) | 0.25% | 4,480 | 15,898 | — | 9.65% | 111.7% | — |
| 6 months | 2.65% | 4,844 | −4,208 | 85.0% | 10.17% | 70.6% | 100.0% |
| 12 months | 3.61% | 4,630 | −11,117 | 99.0% | 10.67% | 60.8% | 100.0% |
| 24 months | 4.15% | 4,379 | −14,730 | 99.8% | 11.55% | 56.3% | 100.0% |

### Table 2: strategies at 12 months

| Strategy | Mean NII | Mean EVE | P(EVE ≤ 0) | Mean CET1 | Mean LCR | DV01 ($M/bp) |
|---|---|---|---|---|---|---|
| No action | 4,630 | −11,117 | 99.0% | 10.67% | 60.8% | −116 |
| Mortgage securitisation ($30bn) | 4,823 | −3,482 | 82.5% | 10.99% | 120.3% | −83 |
| Pay-fixed swap ($70bn, 2%, 7y) | 5,758 | 844 | 37.1% | 11.42% | 60.8% | −67 |
| Deposit restructuring ($30bn) | 4,787 | −10,133 | 98.6% | 10.78% | 77.7% | −113 |
| FHLB liquidity (+$15bn) | 4,871 | −10,719 | 98.9% | 10.83% | 90.6% | −115 |
| Capital raise (+$2.1bn) | 4,706 | −9,017 | 96.7% | 12.37% | 65.0% | −116 |
| **Full package** | **6,425** | **11,961** | **0.0%** | **13.72%** | **197.0%** | **−29** |

## Assumptions and limits

Amounts come from the data. Durations, deposit betas, run-off rates and the terms of each strategy are my own assumptions, all declared in `src/bank_model.py`. The balance sheet is static, with no growth, prepayments or credit losses, and long yields move in parallel at 0.8× the policy rate. Deposit outflows depend on rates only, while the real 2023 run was a confidence shock. Strategies are executed without frictions: in 2022 the mortgages would have sold below par. The results describe the bank's structural exposure; they are not a forecast.

## Code

```
├── run_all.py                     runs the whole analysis in order
├── data/                          public filings data (Excel)
├── src/
│   ├── data_loader.py             reads and reconciles the inputs
│   └── bank_model.py              CIR engine, balance sheet, NII/EVE/CET1/LCR, strategies
├── scripts/
│   ├── 01_data_check.py           inputs and reconciliation checks
│   ├── 02_rate_simulation.py      CIR paths, validation, antithetic variates
│   ├── 03_duration_dv01.py        duration gap and DV01
│   ├── 04_nii_eve.py              earnings and economic value
│   ├── 05_capital_liquidity.py    CET1 and LCR
│   ├── 06_hedging_strategies.py   five levers vs no action
│   └── 07_figures.py              charts, saved to figures/
└── results/                       tables produced by the scripts
```

```
pip install -r requirements.txt
python run_all.py
```

## Contact

Raffaele De Simone
