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
| `results/ablation_RC.csv` | single-chain per-term ablation (Section 10.2) |
| `results/factorial_RC.csv` | full 2³ mechanism factorial, additivity check (Section 10.3) |
| `results/sigma_channels.csv` | `sigma` swept against mean, sd, 5th pct, expected shortfall (Section 10.4) |
| `results/scenarios_RC.csv` | seven single-chain scenarios, terms + Monte Carlo outcomes (Section 10.5) |
| `results/elasticity_RC.csv` | `d ln R / d ln x` per lever per scenario (Section 10.6) |
| `results/T_sweep_RC.csv` | terms and outcomes vs inclusion delay `T` (Section 10.7) |
| `results/sizing_RC.csv` | optimal notional vs edge and pool depth (Section 10.8) |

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

---

## 10. Decomposing `R_C` (single-chain)

Section 6 measured the terms of the *cross-chain* metric. That ablation zeroes
`sigma` and `tau` globally, so it strikes the `R_C` and `R_CC` terms together
and every per-term number there is a blend. This section isolates `R_C` by
running `scenarios.single_chain()` (`K1 = K`, `K2 = 0`, `T2 = T`), which zeroes
the `(T2 - T)` drift term.

### 10.1 The three terms

    price_C       = l1 * T^e * sum_k sigma_k     # prices move while you wait
    slippage_C    = l2 * sum_k f_k(V)           # your own trade moves the price
    competition_C = l3 * T * tau                # a rival lands first

On the baseline preset (`T = 11.34` blocks [paper], `sigma = 0.0030`,
`V/L = 0.01`, `tau = 0.002`, `K = 3`, `l3 = 0.5`):

| term | arithmetic | value | share of `R` |
|:--|:--|--:|--:|
| price drift | `1.0 * 11.34 * 0.0090` | 0.10206 | 66.1% |
| slippage | `1.0 * 3 * (0.01/1.01)` | 0.02970 | 19.2% |
| competition | `0.5 * 11.34 * 0.0020` | 0.01134 | 14.7% |
| **`R`** | | **0.15444** | |

`single_chain` halves `l3` deliberately: with `K2 = 0` the paper's equation
still charges `l3 * T * tau` and `l3 * T2 * tau`, and `T2 = T` makes these the
same quantity twice. The halving cancels that artifact so `competition_C +
competition_CC` equals one charge. Part of the competition cost therefore
appears in `R_CC` on this preset, and comparisons must use total `R`.

### 10.2 Per-term ablation — `results/ablation_RC.csv`

200,000 trials per row, bootstrap standard errors, `G = 100 USD`,
`gas = 0.36 USD`:

| term removed | `dR` formula | `dR` simulated | over-charge |
|:--|--:|--:|--:|
| slippage (`V=0`) | 0.02970 | 0.02883 ± 0.00049 | **1.03x** |
| competition (`tau=0`) | 0.02268 | 0.02183 ± 0.00036 | **1.04x** |
| price drift (`sigma=0`) | 0.10206 | 0.00043 ± 0.00047 | unresolved |

Both resolvable terms charge within 4% of what the simulated arbitrageur
actually loses. **`R_C`'s own terms are sound.** The 3.55x over-charge reported
for competition in Section 6 is entirely an `R_CC` defect: `competition_CC`
charges `l3 * T2 * tau`, a race over the second window, but once leg 1 lands the
opportunity is captured and cannot be sniped — panel (a) below.

![R_C decomposition](fig4_RC_decomposition.png)

Panel (b) is the additivity check of Section 10.3; panel (c) is the `sigma`
tail-channel regression of Section 10.4.

### 10.3 Is one-at-a-time ablation valid? — `results/factorial_RC.csv`

Decomposition is exact for the formula (`R` is a sum) but not automatically for
the simulation, where mechanisms can compound — slippage shrinks the position
that drift then acts on. A full 2^3 factorial over the three mechanisms gives:

    sum of individual effects  0.0514
    joint effect               0.0514
    interaction               -2.5%

Small enough that one-at-a-time ablation is sound on this preset. Re-check it on
`cross-chain, thin liquidity`, where `slippage_C` is an order of magnitude
larger.

### 10.4 The `sigma` term is a tail charge in a mean's slot

Section 6 recorded that `sigma` has no resolvable effect on mean PnL. That
finding stands (0.0004 +/- 0.0005), and the mechanism is symmetry: drift is as
likely up as down, so it cancels in expectation.

It does not cancel in the tail. Sweeping `sigma` and regressing what the term
charges against the 5th-percentile shortfall it induces
(`results/sigma_channels.csv`):

    dR_analytic = 3.06 * (5th-pct shortfall) + 0.0002      R^2 = 1.00000

| `sigma` | `R` | mean PnL | 5th pct |
|--:|--:|--:|--:|
| 0.000 | 0.052 | 94.47 | 96.67 |
| 0.003 | 0.154 | 94.56 | 93.34 |
| 0.024 | 0.869 | 94.46 | 69.98 |

An `R^2` of 1.00000 through the origin is not a miscalibrated term. It is a
correctly shaped **tail-risk** charge that has been summed into an
**expected-value** score. The risk is real; the accounting slot is wrong. The
practical consequence: `sigma` belongs in a VaR channel (which
`cross_chain_arbitrage_sim.py` already computes), not in `R`.

This also resolves a tension in `paper_documentation/insights_and_findings.md`,
which justifies fast-RPC infrastructure by an expected-value loss the simulation
does not show. The advice is right; the stated mechanism is not.

### 10.5 Scenario behaviour — `results/scenarios_RC.csv`

Seven single-chain situations recognisable *before* committing capital:

![R_C across scenarios](fig5_RC_scenarios.png)

| scenario | price | slippage | competition | `R` | mean | 5th pct | P(loss) |
|:--|--:|--:|--:|--:|--:|--:|--:|
| stable pools, quiet | 0.027 | 0.030 | 0.023 | 0.080 | 94.16 | 95.46 | 2.3% |
| deep pools, big size | 0.102 | 0.003 | 0.023 | 0.128 | 96.81 | 95.68 | 2.2% |
| baseline (major pools) | 0.102 | 0.030 | 0.023 | 0.154 | 94.20 | 93.01 | 2.2% |
| fast inclusion (5.09 bl) | 0.046 | 0.030 | 0.016 | 0.092 | 95.35 | 94.30 | 1.0% |
| thin liquidity (8%) | 0.102 | 0.222 | 0.023 | 0.347 | 75.37 | 73.77 | 2.2% |
| volatile alt pools | 0.408 | 0.030 | 0.023 | 0.461 | 94.19 | 83.08 | 2.3% |
| contested (botted) | 0.102 | 0.030 | 0.340 | 0.472 | 68.37 | **-0.68** | **28.8%** |

The last two rows carry nearly the same `R` (0.461 vs 0.472) for entirely
different reasons, and they are not equally survivable: the volatile row loses
2.3% of the time, the contested row 28.8%, with a 5th-percentile outcome of
-0.68 USD (gas spent, nothing returned). **`R` alone cannot rank opportunities;
the term mix can.**

### 10.6 Which lever pays — `results/elasticity_RC.csv`

Elasticity `d ln R / d ln x`, i.e. percent reduction in `R` per percent
improvement in each lever:

| scenario | `T` speed | `sigma` pool | `V/L` size | `tau` crowding | best |
|:--|--:|--:|--:|--:|:--|
| stable pools, quiet | 0.63 | 0.34 | 0.37 | 0.28 | `T` |
| baseline | 0.81 | 0.66 | 0.19 | 0.15 | `T` |
| volatile alt pools | 0.94 | 0.89 | 0.06 | 0.05 | `T` |
| thin liquidity (8%) | 0.36 | 0.29 | **0.59** | 0.07 | `V/L` |
| contested (botted) | 0.94 | 0.22 | 0.06 | **0.72** | `T` |
| fast inclusion | 0.61 | 0.50 | 0.32 | 0.18 | `T` |
| deep pools, big size | 0.98 | 0.80 | 0.02 | 0.18 | `T` |

`T` dominates in 6 of 7 scenarios, because it appears in *two* of the three
terms — cutting latency shrinks drift and competition together. Slippage is the
only term independent of `T`. The exception is thin liquidity, where size beats
speed: faster execution cannot offset your own price impact.

### 10.7 The latency cliff — `results/T_sweep_RC.csv`

Frontrunning is a Poisson race, `P(frontrun) = 1 - exp(-tau*T)`, and a lost race
returns nothing while still costing gas. The threshold where the
5th-percentile outcome flips from profit to total loss:

| `tau` | `P = 5%` at | `P = 25%` at |
|:--|--:|--:|
| 0.002 (quiet) | `T` = 25.6 blocks | `T` = 143.8 blocks |
| 0.030 (contested) | `T` = **1.71 blocks** | `T` = 9.6 blocks |

The paper's measured mean duration is 11.34 blocks [paper] — comfortably inside
the quiet threshold, hopelessly outside the contested one. Identical latency,
opposite verdict.

### 10.8 Optimal trade size — `results/sizing_RC.csv`

Net profit in USD for edge `m` on a pool of reserve `L` with `K` swaps:

    net(V) = m*V - K * (v/(1+v)) * V - gas,     v = V/L

Maximising gives, exact to first order in `m` and within 2.5% over the tested
range (`m` from 0.3% to 10%; the approximation degrades as `m` grows — 0.08% at
`m = 0.3%`, 2.5% at `m = 10%`):

    V* ~= (m / 2K) * L          net(V*) ~= m^2 * L / (4K) - gas

Two consequences. The optimal *fraction* of the pool is scale-free — it does not
depend on `L` at all. And profit scales as `m^2`, so doubling the edge
quadruples profit, while halving the swap count `K` doubles it.

At `m = 0.3%`, `L = 500k USD`, `K = 3`, `gas = 0.68 USD` [paper, PancakeSwap
3-swap] the optimum is **-0.30 USD**. The fee exceeds the entire theoretical
maximum: that opportunity is unprofitable at *every* size, and no latency
improvement changes it.

### 10.9 Unit convention: notional vs revenue

`cpmm_slippage(V/L)` and `sigma` are fractions of the traded **notional** `V`,
while `R` is a fraction of gross **revenue** `G`. The paper's equation carries
no `V/G` factor, i.e. it implicitly assumes `V == G`.

`RiskParams.notional_usd` makes that assumption explicit:

- `None` (default) — reproduces the paper's convention exactly. Every number in
  this document and every CSV in `results/` uses it.
- a value — charges slippage and drift on the notional they physically act on,
  via `model.revenue_scale`.

`xchain_risk/test_units.py` pins both: that the default reproduces the published
`R = 0.15444`, mean 94.45, 5th pct 93.33; and that with `notional_usd` set the
simulator reproduces the independent closed-form optimum of Section 10.8 to
within 0.05 USD. Section 10.8 is computed in USD directly and does not depend on
the simulator.

### 10.10 Untested modelling choice

`price_C` is linear in `T`. A diffusive reading would make exposure grow as
`sqrt(T)`; at `T = 11.34` the two differ by a factor of ~3.4, a large share of
the over-charge in Section 6. `RiskParams.vol_time_exp` switches between them
(default `1.0` = the paper's reading) and the same ablation machinery tests it.
Not run here.
