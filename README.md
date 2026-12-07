# First Republic Bank: Interest Rate Risk and Balance Sheet Management

Raffaele De Simone · Sapienza University of Rome · course *International Banking and Capital Markets*

Monte Carlo simulation of interest rate risk, liquidity stress and Basel metrics, using First Republic Bank as a case study.

## Project Overview

First Republic Bank failed in May 2023 after a rapid deposit run. The collapse is often described as a liquidity crisis. This project argues that the underlying problem was interest rate risk: a balance sheet of long-duration, fixed-rate assets funded by short-term deposits. The run was the mechanism through which hidden losses became visible.

Using the bank's public filings, Basel metrics and a Monte Carlo simulation of future Fed funds rates, I measure how rising rates affect profitability, economic value and liquidity at 31 December 2021, just before the Fed's 2022 tightening cycle. I then test whether realistic balance-sheet actions would have reduced the vulnerability.

## Research Question

Could First Republic Bank have protected itself, ex ante, against the Federal Reserve tightening cycle?

- How exposed was the balance sheet to rising rates?
- Which Basel indicators signalled the problem, and which did not?
- Could realistic hedging and balance-sheet actions have reduced the exposure?

## Methodology

The analysis combines four steps:

1. Reconstruction of the 31 December 2021 balance sheet from First Republic's public filings (10-K, FFIEC Call Reports), reconciled to reported totals.
2. Interest rate modelling: 100,000 paths of the Fed funds rate over 24 months.
3. Revaluation of the bank on every path: net interest income (NII), economic value of equity (EVE, the Basel IRRBB metric), the CET1 ratio and the liquidity coverage ratio (LCR).
4. Scenario analysis of five management strategies, all run on the same 100,000 paths so that differences come from the strategy and not from simulation noise.

Rates follow a Cox-Ingersoll-Ross (CIR) process: they are pulled towards a long-run level and cannot become negative. The simulated mean is checked against the closed-form CIR mean (3.611% simulated vs 3.589% exact at 12 months).

## Key Findings

- EVE turns negative in almost every rate scenario: at 12 months equity is wiped out in 99.0% of paths.
- The LCR falls well below the Basel minimum of 100% in every scenario.
- CET1 stays above regulatory minimums and even rises, because retained earnings accumulate and unrealised losses are not deducted.
- Regulatory capital looks adequate while economic value collapses.
- The main vulnerability is the duration mismatch (assets 7.06 years, liabilities 0.70 years), not credit quality.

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

## Charts

![Rate paths](figures/fig1_rate_paths.png)

*Figure 1.* Two hundred of the 100,000 simulated Fed funds paths are drawn for readability; the mean (black) and the 95th percentile (red, dashed) are computed on all 100,000. Rates start at 0.25% in December 2021 and reach a mean of 3.6% after 12 months, with the 95th percentile close to 5%. First Republic's balance sheet was built in a low-rate environment: when rates rise this fast, the value of long-duration mortgages falls while deposits become more expensive and less stable. The simulated mean matches the exact CIR mean (3.611% vs 3.589% at 12 months).

![NII and EVE distributions](figures/fig2_nii_eve_distributions.png)

*Figure 2.* This is the central result of the project, shown as the distribution of outcomes at 12 months across the 100,000 paths. Net interest income stays close to today's level (the red bars, below today's NII, are 15.3% of paths), so the bank looks profitable. The economic value of equity, which values the whole balance sheet at market rates, is below zero in 99.0% of paths: the bank is insolvent on an economic basis while its income statement still looks healthy. Earnings hide the loss in the value of fixed-rate assets.

![EVE before and after](figures/fig3_eve_before_after.png)

*Figure 3.* The same EVE distribution before and after the full package of strategies. Without action almost the whole distribution is below zero. With the package, equity is positive in every one of the 100,000 paths, centred around $12bn.

![NII before and after](figures/fig4_nii_before_after.png)

*Figure 4.* NII paths before and after. Without action NII first rises, because floating-rate assets reprice before deposits do, and then falls as deposit costs catch up. With the package NII starts much lower, at $1.9bn against $4.5bn, because the swap pays 2% fixed while receiving the 0.25% floating rate, and then rises as rates go up. This is the cost of the hedge, paid in current earnings. Red lines are paths ending below the starting NII at 12 months.

![Impact of the strategies](figures/fig5_impact_strategies.png)

*Figure 5.* No action against the full package at 12 months, with the regulatory limits. The package lifts the LCR from 60.8% to 197.0%, well above the Basel III minimum of 100%, and CET1 from 10.67% to 13.72%. CET1 passes even without action: unrealised losses on loans and held-to-maturity securities are not deducted from regulatory capital, so the capital ratio did not signal the problem. The change in EVE improves from −172% to −39% of Tier 1 but remains beyond the 15% Basel IRRBB outlier limit, so the package makes the bank safer, not compliant on this test.

![Balance sheet](figures/fig6_balance_sheet.png)

*Figure 6.* How the strategies change the balance sheet. Securitisation and the extra FHLB advances raise cash and liquid assets from $13bn to $60bn, shrinking the share of residential mortgages from 42% to 24% of assets. The balance sheet grows from $181.1bn to $198.2bn, funded by $15bn of new advances and $2.1bn of new equity. The swap does not appear here because it is off-balance-sheet.

## Management Strategies

Five actions are tested at 12 months on the same rate paths.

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

### Table 3 — before and after
*Same 100,000 rate paths*

| | Horizon | Mean NII ($M) | Mean EVE ($M) | P(equity ≤ 0) | Mean CET1 | Mean LCR | P(LCR < 100%) | DV01 ($M/bp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| No action | 12m | 4,630 | −11,117 | 99.0% | 10.67% | 60.8% | 100.0% | −116 |
| No action | 24m | 4,379 | −14,730 | 99.8% | 11.55% | 56.3% | 100.0% | −116 |
| All five combined | 12m | 6,425 | 11,961 | 0.0% | 13.72% | 197.0% | 0.0% | −29 |
| All five combined | 24m | 6,944 | 11,281 | 0.0% | 16.89% | 184.9% | 0.0% | −29 |

With the full package, equity is positive and the LCR is above 100% in all 100,000 paths. Two caveats remain: the change in EVE is still beyond the 15% IRRBB outlier limit (−39% of Tier 1), and a residual duration exposure remains (DV01 of −$29M per bp). The bank is safer, not immune, and the hedge costs current income (Figure 4).

## Modelling Assumptions

Dollar amounts are data. How the balance sheet reacts to rates is a set of modelling assumptions, each tagged `[ASSUMPTION]` in `code/main.py`.

**Interest rate assumptions.** The mean-reversion speed (1.8) and long-run level (4.25%) are calibrated by judgement so that the 12-month mean rate is close to the path the Fed followed in 2022. Volatility (0.08) is chosen to give a plausible spread of scenarios. None of them is estimated statistically on historical data.

**Deposit behaviour assumptions.** Deposit rates adjust gradually (25% of the gap per month) with betas between 0.30 and 0.90 on interest-bearing products. Non-interest-bearing balances migrate to paying accounts as rates rise. Uninsured deposits run off at 25% over 30 days in the base case, with an extra 5 percentage points for every 1 percentage point of rate increase, capped at 80%. Insured deposits run off at 5%.

**Balance-sheet assumptions.** Durations are typical values by asset class (for example 11 years for single-family mortgages, 8 for securities, 7 for multifamily and CRE, under 1 year for most deposits), since First Republic does not publish them at this level. Long-term yields move 0.8 times the Fed funds change. The fixed-rate yield is calibrated so that interest income matches Q4 2021.

**Basel and liquidity assumptions.** Securities count as HQLA at 85% of market value. The EVE outlier threshold is 15% of Tier 1 capital, as in the Basel IRRBB standard. The strategy sizes are chosen to be of the same order as the gap the model finds; they are illustrative, not actions First Republic took.

## Limitations

The balance sheet is static: no growth and no credit losses. Rates move in a parallel shift. Deposit run-off depends only on rates, whereas the actual March 2023 run was also a confidence shock that the model does not capture. The swap's negative carry is included, but fees, collateral and any loss on selling mortgages below par are not, which flatters securitisation in particular. These results describe the bank's structural exposure to rates, not a forecast of what would have happened.

## Code Structure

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
