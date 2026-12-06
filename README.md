# First Republic Bank: interest rate risk and balance sheet management

Raffaele De Simone · Sapienza University of Rome · course *International Banking and Capital Markets*

---

This repository presents a Monte Carlo stress test of First Republic Bank's balance sheet at 31 December 2021, just before the Fed's 2022 hiking cycle. First Republic failed in May 2023 not because of bad loans but because its balance sheet could not withstand rising rates.

I simulate 100,000 paths of the Fed funds rate with a CIR model, and on every path I revalue the bank: net interest income (NII), economic value of equity (EVE, the Basel IRRBB metric), the CET1 capital ratio and the liquidity coverage ratio (LCR). I then compare five balance-sheet strategies on the same 100,000 paths, so the differences between them come from the strategy and not from simulation noise.

Balance sheet, income statement, deposit and capital figures are from First Republic's public filings (10-K, FFIEC Call Reports).

## Charts

![Rate paths](figures/fig1_rate_paths.png)

![NII vs EVE](figures/fig2_nii_vs_eve.png)

![CET1 vs LCR](figures/fig3_cet1_vs_lcr.png)

![Strategies](figures/fig4_strategies.png)

*NII, EVE, CET1 and LCR are the metrics Basel's IRRBB framework and US prudential regulation require banks to monitor for interest rate risk.*

## Results

### Table 1 — the bank with no action
*Hiking scenario, 100,000 paths*

| | At start | 6 months | 12 months | 24 months |
|---|---:|---:|---:|---:|
| Mean Fed funds rate | 0.25% | 2.65% | 3.61% | 4.15% |
| Net interest income ($M) | 4,480 | 4,844 | 4,630 | 4,379 |
| Economic value of equity ($M) | 15,898 | −4,208 | −11,117 | −14,730 |
| P(equity ≤ 0) | — | 85.0% | 99.0% | 99.8% |
| CET1 ratio | 9.65% | 10.17% | 10.67% | 11.55% |
| Liquidity coverage ratio | 111.7% | 70.6% | 60.8% | 56.3% |

Duration gap: 6.36 years (assets 7.06y, liabilities 0.70y). DV01: −$116M per +1bp.

### Table 2 — strategies compared, 12 months
*Same 100,000 rate paths for every row*

| Strategy | P(equity ≤ 0) | Mean LCR | Mean CET1 | DV01 ($M/bp) |
|---|---:|---:|---:|---:|
| No action | 99.0% | 60.8% | 10.67% | −116 |
| 1 — Mortgage securitisation ($30bn) | 82.5% | 120.3% | 10.99% | −83 |
| 2 — Pay-fixed interest rate swap ($70bn) | 37.1% | 60.8% | 11.42% | −67 |
| 3 — Deposit restructuring ($30bn) | 98.6% | 77.7% | 10.78% | −113 |
| 4 — FHLB liquidity enhancement (+$15bn) | 98.9% | 90.6% | 10.83% | −115 |
| 5 — Capital raise (+$2.1bn) | 96.7% | 65.0% | 12.37% | −116 |
| All five combined | 0.0% | 197.0% | 13.72% | −29 |

The swap is what closes the EVE gap; securitisation is what restores the LCR. No single lever fixes both.

## Assumptions and limits

Dollar amounts are data; everything about how the balance sheet reacts to rates (durations, deposit betas, run-off speeds, the terms of each strategy) is a modelling assumption, declared in `code/main.py`. The balance sheet is static (no growth, no credit losses), rates move in a parallel shift, and deposit run-off depends only on rates — the actual March 2023 run was also a confidence shock. Strategies are modelled without execution costs. These results describe the bank's structural exposure to rates, not a forecast of what would have happened.

## Code

```
├── code/
│   └── main.py        reads data/, simulates rates, computes metrics, runs strategies, writes results/ and figures/
├── data/               public filings data (Excel)
├── results/            tables produced by main.py
└── figures/            charts produced by main.py
```

```bash
pip install numpy matplotlib openpyxl
python code/main.py
```

`main.py` is organised in six numbered sections: data, rates (CIR), balance sheet, metrics (NII/EVE/CET1/LCR), strategies, and the run that produces the tables and charts above.

## Contact

Raffaele De Simone
