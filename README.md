# First Republic Bank — Interest Rate Risk & Balance Sheet Management

*Monte Carlo stress test · Basel IRRBB, CET1, LCR · Python*

**Raffaele De Simone** — Sapienza University of Rome, M.Sc. in Finance
Course project, *International Banking and Capital Markets*

---

First Republic Bank failed in May 2023, not because of bad loans but because its balance sheet could not withstand rising interest rates. This project rebuilds that risk with a Monte Carlo stress test: starting from the bank's balance sheet at 31 December 2021, I simulate **100,000 paths of the Fed funds rate** and measure the impact on earnings (NII), economic value (EVE), capital (CET1) and liquidity (LCR), then test five hedging strategies on the same paths.

> The idea of a Monte Carlo simulation is simple: instead of guessing one future for interest rates, generate 100,000 different possible futures and see what happens to the bank in each one. That is what reveals the risk a single forecast would hide.

**Data:** First Republic's public filings (10-K, FFIEC Call Reports).

---

## Charts

![Rate paths](figures/fig1_rate_paths.png)

100,000 simulated paths of the Fed funds rate. The model is checked against the exact formula for its mean (3.61% simulated vs 3.59% exact at 12 months).

![NII vs EVE](figures/fig2_nii_vs_eve.png)

**Earnings hold, value does not.** After 12 months net interest income is still above its starting level, but the bank's economic value is wiped out in 99% of scenarios.

![CET1 vs LCR](figures/fig3_cet1_vs_lcr.png)

**The accounting illusion.** The regulatory capital ratio (CET1) keeps rising. The liquidity ratio (LCR) falls below its minimum in every scenario.

![Strategies](figures/fig4_strategies.png)

**No single action is enough.** Only the combination of all five strategies brings the risk of insolvency to zero.

---

## Results

### The bank with no action
*Hiking scenario, 100,000 paths*

| | At start | 6 months | 12 months | 24 months |
|---|---:|---:|---:|---:|
| Mean Fed funds rate | 0.25% | 2.65% | 3.61% | 4.15% |
| Net interest income ($M) | 4,480 | 4,844 | 4,630 | 4,379 |
| Economic value of equity ($M) | 15,898 | −4,208 | −11,117 | −14,730 |
| Probability equity is wiped out | — | 85% | 99% | 100% |
| CET1 capital ratio | 9.65% | 10.17% | 10.67% | 11.55% |
| Liquidity coverage ratio | 112% | 71% | 61% | 56% |

Duration gap **6.4 years**. Every +1bp of rates costs the bank **$116M** of economic value (DV01).

### Strategies compared
*At 12 months — each row changes the balance sheet in one way; all are tested on the same 100,000 rate paths, so the differences come from the strategy, not from chance*

| Strategy | What it does | Risk of insolvency | Liquidity ratio |
|---|---|---:|---:|
| No action | — | 99% | 61% |
| 1 · Securitisation | Sell $30bn of mortgages for cash | 83% | 120% |
| 2 · Interest rate swap | $70bn pay-fixed swap | 37% | 61% |
| 3 · Deposit restructuring | Move $30bn into insured, termed deposits | 99% | 78% |
| 4 · Liquidity enhancement | +$15bn in new FHLB borrowing | 99% | 91% |
| 5 · Capital raise | +$2.1bn of new equity | 97% | 65% |
| **All five together** | *Combined* | **0%** | **197%** |

The swap is what fixes economic value; securitisation is what fixes liquidity. No single action solves both.

---

## Assumptions and limits

Dollar amounts come from the filings; everything about *how* the balance sheet reacts to rates (durations, deposit betas, run-off speeds, the terms of each strategy) is my own modelling assumption, declared in `code/analysis.py`. The balance sheet is static (no growth, no credit losses), rates move in a parallel shift, and deposit outflows depend only on rates — the real 2023 run was also a confidence shock. Strategies are modelled without execution costs. The results describe the bank's structural exposure, not a forecast.

---

## Code

One script, [`code/analysis.py`](code/analysis.py), organised in numbered sections and commented throughout:

| Section | What it does |
|---|---|
| 1. Data | Reads the Excel files in `data/` and checks they reconcile |
| 2. Rates | Simulates the Fed funds rate (CIR model) and validates it |
| 3. Balance sheet | Builds the bank from the data and the assumptions |
| 4. Metrics | Turns a rate path into NII, EVE, CET1, LCR |
| 5. Strategies | The five management actions |
| 6. Run | Produces the tables in `results/` and the charts in `figures/` |

```bash
pip install numpy matplotlib openpyxl
python code/analysis.py
```

```
├── README.md
├── LICENSE
├── code/
│   └── analysis.py    the whole model, one file
├── data/               public filings data (Excel)
├── results/            tables produced by analysis.py
└── figures/            charts produced by analysis.py
```

---

**Raffaele De Simone** · [GitHub](https://github.com/raffaeledesimone04-designs)
