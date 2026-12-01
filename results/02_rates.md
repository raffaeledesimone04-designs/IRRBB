### Fed rate mean: simulation vs exact formula (100,000 paths)

| Scenario | Horizon | Exact mean | Sim. 1 step/month | Sim. 4 steps/month | Sim. 12 steps/month |
|---|---|---|---|---|---|
| a = 0.5 (slow normalisation) | 6 months | 1.135% | 1.151% | 1.139% | 1.136% |
| a = 0.5 (slow normalisation) | 12 months | 1.824% | 1.850% | 1.831% | 1.826% |
| a = 0.5 (slow normalisation) | 24 months | 2.778% | 2.808% | 2.786% | 2.781% |
| a = 1.8 (hiking cycle) | 6 months | 2.624% | 2.741% | 2.652% | 2.633% |
| a = 1.8 (hiking cycle) | 12 months | 3.589% | 3.681% | 3.611% | 3.596% |
| a = 1.8 (hiking cycle) | 24 months | 4.141% | 4.169% | 4.148% | 4.143% |

### Fed rate standard deviation

| Scenario | Horizon | Exact std | Simulated std (12 steps/month) |
|---|---|---|---|
| a = 0.5 (slow normalisation) | 12 months | 0.705% | 0.707% |
| a = 0.5 (slow normalisation) | 24 months | 1.078% | 1.080% |
| a = 1.8 (hiking cycle) | 12 months | 0.734% | 0.738% |
| a = 1.8 (hiking cycle) | 24 months | 0.847% | 0.850% |

### Antithetic variates

Std error of the 12-month mean estimate (10,000 paths, 40 seeds): plain 0.0089 pp, antithetic 0.0010 pp -> error reduced about 8.5x.
