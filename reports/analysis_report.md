# Zippto Night Owl Intelligence — Full Analytical Report

## 1. Data Quality Audit
- Raw rows: **340,249** → After `order_id` dedup: **336,547** (-3,702: 1,133 exact + 2,569 format variants; 0 real conflicts post-normalization).
- UTC timestamps converted to IST: **102,224** (`source_system = 'legacy_pos'` and trailing `'Z'` agree 100%). Reclassified **10,206** Day→Night and **7,504** Night→Day rows.
- City spelling corrections: **102,359** raw rows standardized; 0 mismatches with `stores.csv` post-cleaning.
- Test orders excluded: **917** raw (**900** post-dedup, customer `C_TEST_QA`).
- Refund rows separated & linked: **10,005** dedup rows (₹3,374,553.45). Every refund is stamped **360 min (6 hrs)** after the parent order — linking by `base_order_id` prevented **4,303** night/day flips and **33** launch-date flips.
- Final reconciled delivered orders: **316,981** (Balanced: `True`).

## 2. Unit Economics (Since Launch)
- Night orders: **29,343** | Net Rev/ord: ₹113.71 | Rider: ₹58.00 | Pack: ₹7.00 | Store Cost: ₹70.23 | **CM/ord: -₹21.52** (Total: -₹631,513).
- Day orders: **144,383** | Net Rev/ord: ₹138.99 | Rider: ₹34.81 | Pack: ₹7.00 | Store Cost: ₹0.00 | **CM/ord: ₹97.17** (Total: ₹14,030,314).

## 3. Experiment Findings (Free Delivery vs Control, ITT N = 42,000)
| Level | Metric | Control | Treatment | Diff | Lift % | p-value | FDR p | Test |
|---|---|---:|---:|---:|---:|---:|---:|---|
| User (ITT) | Night Conversion Rate (%) | 21.1750 | 21.5281 | +0.3531 | +1.67% | 0.3773 | 0.3773 | Two-Proportion z-Test |
| User (ITT) | Night Repeat Rate — All Users (%) | 17.6299 | 18.9686 | +1.3387 | +7.59% | 0.0004 | 0.0006 | Two-Proportion z-Test |
| User (ITT) | Night Orders / Assigned User | 0.6501 | 0.7467 | +0.0966 | +14.86% | < 0.0001 | < 0.0001 | Welch's t-Test |
| User (ITT) | Total Orders / Assigned User | 4.0714 | 4.2006 | +0.1292 | +3.17% | 0.0001 | 0.0002 | Welch's t-Test |
| User (ITT) | Day Orders / Assigned User | 3.4213 | 3.4539 | +0.0326 | +0.95% | 0.2752 | 0.3440 | Welch's t-Test |
| User (ITT) | GMV / Assigned User (₹) | 2272.4585 | 2346.4252 | +73.9667 | +3.25% | 0.0001 | 0.0002 | Welch's t-Test + Bootstrap CI |
| User (ITT) | Net Revenue / Assigned User (₹) | 557.1441 | 557.3239 | +0.1798 | +0.03% | 0.9691 | 0.9691 | Welch's t-Test + Bootstrap CI |
| User (ITT) | Contribution Margin / Assigned User (₹) | 326.1314 | 311.9727 | -14.1587 | -4.34% | < 0.0001 | < 0.0001 | Welch's t-Test + Bootstrap CI |
| User (ITT) | Night CM / Assigned User (₹) | -5.4058 | -24.5768 | -19.1711 | N/A (neg base) | < 0.0001 | < 0.0001 | Welch's t-Test + Bootstrap CI |
| Conditional | Night Repeat Rate — Converters Only (%) | 83.2580 | 88.1110 | +4.8529 | +5.83% | < 0.0001 | < 0.0001 | Two-Proportion z-Test |
| Order (Night) | Night AOV — GMV / Order (₹) | 474.5427 | 475.5359 | +0.9932 | +0.21% | 0.7081 | 0.7868 | OLS (User-Clustered SE) |
| Order (Night) | Night CM / Order (₹) | -8.3149 | -32.9137 | -24.5987 | N/A (neg base) | < 0.0001 | < 0.0001 | OLS (User-Clustered SE) |
| Order (Night) | Night Net Revenue / Order (₹) | 126.9853 | 102.2584 | -24.7269 | -19.47% | < 0.0001 | < 0.0001 | OLS (User-Clustered SE) |

## 4. Four-Week Demand Forecast (Weeks 17–20)
- Selected model: **Simple Exp. Smoothing** (14-day temporal holdout MAE = 16.09, RMSE = 23.58, MAPE = 3.28%).
- Expected total night orders (next 28 days): **14,174**.
| Model | MAE | RMSE | MAPE % |
|---|---:|---:|---:|
| Simple Exp. Smoothing | 16.09 | 23.58 | 3.28% |
| 7-Day Moving Average | 17.54 | 24.71 | 3.57% |
| Trend + DoW Regression | 23.23 | 26.59 | 4.54% |
| Holt-Winters (Add, P=7) | 23.60 | 26.70 | 4.61% |
| Seasonal Naive (Lag-7) | 19.36 | 27.33 | 3.91% |