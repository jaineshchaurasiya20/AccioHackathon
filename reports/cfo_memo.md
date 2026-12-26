# Zippto Night Owl: Strategic Profitability Assessment

**TO:** Chief Financial Officer & Executive Leadership  
**FROM:** Zippto Analytics & Experimentation Team  
**DATE:** 26 December 2026  
**SUBJECT:** 8-Week Post-Launch Verdict on Midnight-to-4 AM Delivery Operations

---

## 1. Executive Decision
**REDESIGN THE OPERATING MODEL & CONTINUE SELECTIVELY** — **End the blanket ₹25 free-delivery waiver immediately.** Under standalone ₹25-fee steady state (user-share fixed cost, removing cross-subsidy bias), **Bengaluru** is clearly **night-profitable** (Bengaluru **+₹5.25/user**); **Mumbai** sits near breakeven (**₹-0.48/user** — fixable with light store optimization/basket minimum); while **Gurugram (₹-30.09/user)** and **Hyderabad (₹-28.27/user)** lose heavily and require dark-store consolidation (4 → 2 stores) or pause.

## 2. Three Strongest Pieces of Quantitative Evidence
1. **Fully Loaded Night Contribution Margin is -₹21.52/order (-₹631,513 over 8 weeks; -₹4,104,837 annualized):** Despite positive variable CM (₹48.71/order before fixed store cost), high night rider cost (₹58.00 vs ₹34.00 daytime) and fixed store-night costs (₹2,300/store/night = **₹70.23/order** across 896 store-nights) squeeze net margin. By contrast, Day operations generate **₹97.17/order** (₹14,030,314 over 8 weeks).
2. **City-Level Density Drives a Massive Profitability Spread:** **Bengaluru** achieves **-₹1.77/night order** (-₹17,816 total across 10,070 orders), while **Hyderabad** posts **-₹52.14/night order** (-₹263,896 total across 5,061 orders) because fixed store cost consumes ₹101.80/order.
3. **Free Delivery Lifts Demand, Not Profit:** In the randomized 42,000-user experiment (SRM p = 0.3389), waiving the ₹25 night delivery fee increased night orders/user by **+14.86%** (`14.8550%`, p = < 0.0001), but **waived ₹393,850 in delivery fees** and shifted Night CM/assigned user by **-₹19.17** (p = < 0.0001). Daytime spillover was **+0.95%** (p = 0.2752).

## 3. Unit Economics & City-Level Table (8-Week Post-Launch)
| City | Night Orders | Net Rev / Ord | Rider + Pack | Store Cost / Ord | CM / Order | Total 8W CM | Recommendation |
|---|---:|---:|---:|---:|---:|---:|---|
| Bengaluru | 10,070 | ₹114.39 | ₹65.00 | ₹51.16 | -₹1.77 | -₹17,816 | Consolidate stores / pause |
| Mumbai | 8,973 | ₹113.01 | ₹65.00 | ₹57.42 | -₹9.41 | -₹84,422 | Consolidate stores / pause |
| Gurugram | 5,239 | ₹112.68 | ₹65.00 | ₹98.34 | -₹50.65 | -₹265,380 | Consolidate stores / pause |
| Hyderabad | 5,061 | ₹114.65 | ₹65.00 | ₹101.80 | -₹52.14 | -₹263,896 | Consolidate stores / pause |

## 4. Experiment & Habit-Building Verdict
- **Novelty check (W9–W16):** Interaction slope `treat × week` = `-0.003375` (p = < 0.0001). Statistically significant novelty decay detected: the free-delivery lift weakens over the 8-week window.
- **Night repeat rate:** **85.72%** of night buyers ordered ≥2 times in 8 weeks.
- **Daytime crossover caveat:** Night buyers placed more day orders post-launch (+0.002), **but were already heavier buyers pre-launch** (+0.055). Pre→post DiD = -0.053 (p = 0.0889). Growth's 'halo effect' claim is largely selection bias.

## 5. Key Risks & Limitations
- Fixed store-night shutdown savings assume dark-store night staffing/utility costs can actually be exited cleanly.
- Post-refund sensitivity (22% on `GMV - refund - discount`) lowers Night CM/order further to **-₹24.36/order**.
- Only 8 weeks of night history exist; seasonal holiday peaks are not yet captured.

## 6. Recommended Next Steps (30–60 Days)
1. **End the blanket ₹25 free-delivery waiver immediately** — recover fee revenue and re-test targeted waivers (e.g., minimum basket ₹500+).
2. **Protect core density in Bengaluru** and consolidate from 4 → 2 night-enabled dark stores in low-density cities (Hyderabad), doubling orders/store-night to halve fixed cost/order.
3. **Track 4-week post-change forecast** (baseline Weeks 17–20: ~14,174 orders using Simple Exp. Smoothing, RMSE 23.6/day) and reassess after restoring fees.