# The cross-chain arbitrage risk metric R — reference and simulation study

Companion to Mazor & Rottenstreich, *Cross-chain Arbitrage in Decentralized
Exchanges: An Empirical Study and Risk Analysis*, IEEE TNSM, January 2026,
Section VI.

Everything below is reproduced by

```bash
python -m xchain_risk.run --config xchain_risk/config.yaml --out results/
```

---

## 1. What R is, and what it is not

R is **not an error metric in the statistical sense**. There is no ground-truth
value it measures distance from, and it is not an MAE, RMSE, or residual. It is
a **multiplicative haircut on expected revenue**:

```
net expected revenue  =  (1 − R) · G_expected
```

`G_expected` is the gross revenue the arbitrage framework predicts for an
opportunity, already net of gas and commission fees. R is the fraction of that
the paper says you should expect to lose to risk. Read it as:

| R | reading |
|---|---|
| 0 | risk-free; you capture the full predicted revenue |
| 0.4 | expect to keep 60% of what the opportunity looks worth on paper |
| 1 | the opportunity is worthless |
| > 1 | the attempt is expected to lose money outright |

R > 1 is reachable — nothing in the formula bounds it — and several plausible
parameter settings produce it (§5).

## 2. The formula, term by term

```
R  =  R_C  +  R_CC                                                        (1)

R_C  =  λ₁ · T · Σ_{k=1..K} σ_k        price drift over the exposure window
      + λ₂ · Σ_{k=1..K} f_k(V)         price impact of your own swaps
      + λ₃ · T · τ                     losing the race to a competitor       (2)

R_CC =  λ₁ · (T₂ − T) · Σ_{k=K₁+1..K} σ_k   leg 2 is exposed longer
      + λ₃ · T₂ · τ                          competition over that window
      + 2 · p_e                              leg 2 can fail non-atomically   (3)
```

**Symbols** (Table III of the paper):

| symbol | meaning | unit |
|---|---|---|
| `K`, `K₁`, `K₂` | swaps total / on chain 1 / on chain 2, `K = K₁ + K₂` | count |
| `T` | implementation time of the first transaction | blocks |
| `T₂` | implementation time of the second transaction, `T₂ ≥ T` | blocks |
| `σ_k` | volatility of pool `k` | per block |
| `τ` | competition risk per unit time | per block |
| `f_k(V)` | risk implied by trading volume `V` in pool `k` | fraction |
| `p_e` | probability a transaction fails to implement | probability |
| `λ₁, λ₂, λ₃` | weights on the three risk factors | — |

**The split is the point.** `R_C` is the risk this arbitrage would carry
entirely on one chain. `R_CC` is the *surcharge* for it being cross-chain, and
it has two distinct sources:

- **Extra exposure.** Leg 2 executes at `T₂`, not `T`. Only leg-2 pools are
  charged `(T₂ − T)·σ_k`, because leg-1 pools are already settled by then.
- **Non-atomicity.** Unlike a single-chain arbitrage, which reverts as one
  transaction if any part fails, a cross-chain cycle can land leg 1 and lose
  leg 2. The factor `2·p_e` rather than `p_e` reflects the paper's assumption
  that failure costs you the forgone gain *and* a loss of comparable magnitude
  (inventory stranded on the wrong chain).

### Two things the paper leaves open, and what this implementation does

**`f_k(V)` is unspecified** — the paper calls it "the implied risk" of the
traded volume without giving a functional form. `model.cpmm_slippage` derives
one from the constant-product bonding curve of Section II. Writing `v = V/α`
(trade size as a fraction of the pool's input reserve) and `γ = 1 − λ_fee`:

```
f_k(V)  =  1 − γ/(1 + γ·v)      →      v/(1 + v)   when fees are excluded
```

This is 0 for an infinitely deep pool, ≈ `v` for small trades, and → 1 as the
trade approaches the reserve size — matching the paper's aspect (iii), that a
shallow pool caps executable size and prices the marginal unit ever worse. It
is verified in code against a direct `cpmm_output` calculation.

**The price-drift term is linear in `T`.** Under a diffusion reading of
"volatility" the exposure would grow as `√T`. `RiskParams.vol_time_exp`
switches between them; it defaults to `1.0`, the paper's form. Every number in
this document uses the paper's form.

## 3. Calibration

Values from the paper are used wherever they exist. Everything else is an
assumption you should vary — all of them live in `config.yaml`.

**From the paper:** mean arbitrage duration 11.34 blocks; PancakeSwap
transaction fees 0.30/0.42/0.68 USD for 1/2/3 swaps, 0.36 USD average;
QuickSwap 3-swap fee 0.035 USD; commissions 0.25% and 0.30%; block times 3 s
(BNB Chain) and 2 s (Polygon); at most 2 swaps per exchange in a cross-chain
cycle; the empirical revenue bands; and the observation that DAI/USDT stayed
within ±1% across both DEXs for most of the month.

**Assumed here:** per-block pool volatilities (0.0008 stable / 0.0030 major /
0.0120 thin alt), competitor arrival rates τ, leg-2 failure probabilities p_e,
trade-size-to-reserve ratios, and `T₂ = 2T` in the baseline. All λ weights are
1.0.

## 4. Anatomy of R across scenarios

![Risk anatomy](fig1_risk_anatomy.png)

| scenario | R_C | R_CC | R | R_CC share | breakeven G (USD) |
|---|---|---|---|---|---|
| single-chain (3 swaps) | 0.143 | 0.011 | **0.154** | 7% | 0.80 |
| stable pools | 0.063 | 0.164 | **0.226** | 72% | 0.88 |
| cross-chain baseline | 0.198 | 0.213 | **0.412** | 52% | 1.16 |
| simultaneous (Fig. 11b) | 0.198 | 0.423 | **0.621** | 68% | 1.79 |
| thin liquidity | 0.455 | 0.213 | **0.668** | 32% | 2.05 |
| slow leg 2 (60 blocks) | 0.198 | 0.512 | **0.710** | 72% | 2.35 |
| congested (high p_e) | 0.198 | 0.513 | **0.712** | 72% | 2.36 |
| volatile alt leg | 0.402 | 0.418 | **0.820** | 51% | 3.78 |
| contested | 0.516 | 0.848 | **1.364** | 62% | ∞ |

The same arbitrage costs **R = 0.154 on one chain and R = 0.412 across two** —
the cross-chain surcharge nearly triples it. In seven of the eight cross-chain
scenarios, over half of R comes from `R_CC`, and in the "stable pools" case
it is 72%: when the trading risk is small, the cross-chain overhead is
essentially all of the risk.

`breakeven G` is the smallest gross revenue at which the attempt still clears
its gas, solving `(1 − R)·G = gas`. At the paper's 3-swap PancakeSwap fee of
0.68 USD, the baseline needs **1.16 USD** of gross revenue and the volatile
case needs **3.78 USD** — both above the paper's two lowest observed revenue
bands.

### Execution ordering

The paper observes (Section VI, observation (ii)) that which leg goes first
matters. Only leg-2 pools are charged `(T₂ − T)·σ_k`, so the cycle should be
oriented to put the *more volatile* pools in leg 1, where they settle sooner.
`results/ordering.csv` confirms this: ordering is irrelevant when both legs
have equal volatility (`R_saved = 0` in seven scenarios), but in "volatile alt
leg" it saves **ΔR = 0.204** — R falls from 0.820 to 0.616 purely by executing
the volatile chain first. That is a free 20-percentage-point reduction in the
haircut, from sequencing alone.

## 5. Sensitivity

![Sensitivity sweeps](fig2_sensitivity.png)

Sweeping each parameter across a plausible range, holding the rest at baseline:

| parameter | swept over | R range |
|---|---|---|
| `σ_k` | 0 → 0.020 /block | 0.208 → **1.568** |
| `τ` | 0 → 0.030 /block | 0.344 → **1.364** |
| `T₂` | 11.34 → 90 blocks | 0.321 → 0.950 |
| `V/reserve` | 0 → 0.15 | 0.372 → 0.894 |
| `p_e` | 0 → 0.30 | 0.312 → 0.912 |

Volatility and competition both drive R past 1 within their ranges — σ crosses
at ≈0.012/block, τ at ≈0.020/block. The other three saturate below 1. So the
metric's verdict on an opportunity is dominated by two parameters that are
also the hardest to measure in practice, which is worth knowing before you
act on an R value.

## 6. Where the formula and the simulation disagree

The pipeline computes R analytically *and* runs a Monte Carlo that plays out
individual attempts under the same parameters — random price drift per leg, a
Poisson front-running race, an explicit non-atomic failure draw. If R were an
unbiased expected-value estimate, `1 − E[PnL]/G` would land on R. It does not.

The ablation (`results/ablation.csv`, 200,000 trials per row) switches off one
risk source at a time and compares how much the formula's R drops against how
much the simulation's mean loss drops:

| risk source removed | ΔR formula | ΔR simulated | over-charge |
|---|---|---|---|
| slippage (`V = 0`) | 0.040 | 0.036 ± 0.001 | 1.11× |
| leg-2 failure (`p_e = 0`) | 0.100 | 0.095 ± 0.001 | 1.06× |
| competition (`τ = 0`) | 0.068 | 0.019 ± 0.001 | **3.55×** |
| price drift (`σ = 0`) | 0.204 | −0.001 ± 0.001 | **no measurable effect** |

**The slippage and non-atomicity terms are sound.** They charge very nearly
what the simulated arbitrageur loses — 1.1× and 1.06×. Both are deterministic
or near-deterministic costs, and the linear form captures them well.

**The competition term over-charges by ~3.5×.** The formula assesses
`λ₃·τ·(T + T₂)` — competition risk over *both* windows. But once leg 1 lands,
the opportunity is captured; no competitor can take it during `T₂`. The
simulation charges the race only over `T`, and the exact probability is
`1 − e^{−τT}` rather than the linear `τT`, which diverges further as `τT`
grows. Across the swept τ range the linear form runs 3.0× to 3.9× the exact
front-running probability.

**The price-drift term charges risk that has no mean cost at all.** Its
simulated effect is −0.001 ± 0.001 — indistinguishable from zero at 200,000
trials — against a formula charge of 0.204. The reason is structural: price
drift is symmetric. It is as likely to move the arbitrage in your favour as
against it, so it widens the *spread* of outcomes without shifting their mean.
The middle panel below shows this directly — the 5th–95th percentile band
fans out with σ while the mean stays flat, and `(1 − R)·G` dives to negative.

![Arbitrageur view](fig3_arbitrageur_view.png)

**What this means for using R.** It is a **conservative screening score**, not
an unbiased forecast of net revenue. It ranks opportunities sensibly — the
ordering of the nine scenarios by R is defensible — but it systematically
reports opportunities as worse than they are, and the bias grows with σ and τ.
The "contested" scenario returns R = 1.364, meaning *this destroys more than
all your capital*, while the simulation of the same parameters shows a **68%
probability of profit**. Treat an R above 1 as "this screen rejects the
opportunity," never as a prediction of loss.

## 7. What an arbitrageur actually experiences

The left panel above is the distribution R is trying to summarise with one
number, and it summarises it poorly. Realised PnL is **trimodal**: a spike at
full loss (leg 2 failed), a spike at minus-gas (front-run), and a tight cluster
near the full opportunity value (success). `(1 − R)·G` — the dashed lines —
falls in the empty gap between these modes. **No individual attempt ever
returns anything near the risk-adjusted expected value.** For the baseline, R
predicts 58.8 USD on a 100 USD opportunity while the median realised outcome is
**95.1 USD** and 92.8% of attempts are profitable.

This is the intuition worth carrying: R correctly describes the long-run
average of a large book of attempts. It describes no single trade. An
arbitrageur running few attempts experiences the modes, not the mean, and their
risk of ruin depends on the left spike — which R folds into the same scalar as
everything else.

The right panel maps this onto the paper's observed revenue bands. Against gas
alone, everything above 0.42 USD looks profitable. Once R is charged:

- The **0.1–0.419 USD band is entirely unviable** in every scenario, including
  single-chain.
- The **0.42–1.89 USD band** survives only partly — 50% of it in the baseline,
  74% single-chain, and **none of it** under thin liquidity, congestion, a slow
  leg 2, or a volatile leg.
- Bands above 1.9 USD survive everywhere except the contested scenario, where
  R > 1 rejects every opportunity at any size.

The paper reports that the great majority of observed opportunities fall in the
low-revenue bands. Charging R eliminates most of them — which is consistent
with the paper's own finding that few opportunities are actually exploited, and
suggests R is capturing something real about why, even where its magnitude is
overstated.

## 8. Outputs

| file | contents |
|---|---|
| `results/scenarios.csv` | per scenario: all six terms, R_C, R_CC, R, Monte Carlo summary, breakeven revenue |
| `results/sweeps.csv` | one-at-a-time sensitivity, long format |
| `results/grid.csv` | two-way `p_e × T₂` grid |
| `results/ordering.csv` | leg-ordering comparison per scenario |
| `results/viability.csv` | revenue band × scenario viability |
| `results/ablation.csv` | per-term formula-vs-simulation deltas with standard errors |
| `results/manifest.json` | config echo, versions, seeds |

## 9. Caveats

- Every `σ_k`, `τ`, and `p_e` here is assumed, not measured. The paper does not
  report them. The scenario *rankings* are robust; the absolute R values are
  only as good as those assumptions.
- The simulation models sequential execution (paper Fig. 11a). Simultaneous
  execution is approximated as `T₂ = T` with elevated `p_e`, which captures the
  timing but not the correlation between the two legs' failure modes.
- A failed leg 2 is charged a loss of exactly `G_expected`, following the
  paper's `2·p_e`. Real recovery cost depends on how far the stranded
  inventory's price moves before you unwind it; the code exposes
  `charge_loss_on_leg2_failure=False` to test the no-loss extreme.
- `f_k(V)` is this implementation's derivation, not the authors'. It is
  labelled as such in `model.py` and can be replaced without touching anything
  else.
