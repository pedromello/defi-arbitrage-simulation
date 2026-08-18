# Sensitivity study of the risk metric *R*

Reproducible study behind Section VI-D of the TNSM manuscript. Everything in
`results/`, `figures/` and `tables/` is generated; nothing here is written by
hand. Regenerate the whole set with:

```bash
python analysis/run_study.py --out analysis/results   # ~6 min, 200k trials/point
python analysis/make_fig12.py analysis/figures
python analysis/make_fig13.py analysis/figures
bash   analysis/build_pdf.sh                          # tables + prose + floats, then compile
```

`build_pdf.sh` runs the four `.tex` generators and compiles
`tables/standalone.pdf`, failing on any overfull box or undefined reference. It
needs a LaTeX engine with `IEEEtran` (verified with `tectonic`, which fetches
packages on first run). To skip compilation, run the generators directly:

```bash
python analysis/make_tables.py      analysis/tables
python analysis/make_subsection.py  analysis/tables
python analysis/make_figures_tex.py analysis/tables
python analysis/make_standalone.py  analysis/tables
```

`--quick` reduces trial counts for a smoke test. Two runs at the same seed
produce byte-identical CSVs.

**Integrating into the manuscript: see `INTEGRATION.md`** — which files to paste,
the three required preamble packages, and the float-numbering assumptions.

## What the study answers

1. **Which risk family dominates, and does that depend on the regime?**
   It does. Price drift leads at the cross-chain baseline (50% of *R*), but
   slippage leads under thin liquidity, competition under a contested pool, and
   non-atomicity under a congested chain. Five of the nine regimes examined have
   a different dominant family from the baseline.
2. **How much does each weight λ matter?** Because *R* is linear in each λ, the
   elasticity of *R* to λ_j equals that family's share of *R* — verified
   numerically, not assumed. The weights are left at 1.0 as published and varied
   only as sensitivity inputs; **no fitted weights are reported.**
3. **Which parameters carry the variance?** Four of ten (*T*, σ₂, λ₁, *T₂/T*)
   carry 78% of first-order variance. Membership is stable across box widths
   ±25% and ±100%; λ₁ and σ₂ swap positions in the wide box.
4. **Which terms can the simulator adjudicate?** Not all of them — see below.

## The bridge problem (read this before trusting a level ratio)

The metric predicts an expected profit decay; the simulator produces a P&L
distribution. Mapping one onto the other requires a choice of outcome metric,
and **no single choice resolves every term**:

| Bridge | Blind to | Because |
|:--|:--|:--|
| `expected` | both drift terms | the simulator's price innovations are zero-mean, so drift cancels in expectation |
| `risk_adj`, `cvar` | — (but weakly) | dispersion is ~99.7% driven by discrete execution failures, not price movement |
| `exec_adj` | competition, non-atomicity | conditioning on success removes the trials where they act |

Every study therefore reports all four bridges from one set of draws, and each
term is read on a bridge that can see it (`informative_bridge` column in
`term_ablation.csv`). Level ratios for the drift terms have a near-zero
denominator and are reported as unstable rather than as a number.

This is a property of the simulator, not a defect in the metric. Where formula
and simulator disagree, the study reports a **refinement priority for future
work**, not a correction to the published form.

## Calibration status

The volatility and hazard ranges in `sensitivity.yaml` are **assumed, not
measured**. Every constant carries a `measured:` or `assumed:` provenance tag in
its YAML comment; `make_tables.py` parses these into the study-configuration
table and asserts that none is missing, so an untagged addition fails loudly
rather than appearing uncaveated in the paper.

Consequence: **the ordering of terms and regimes is robust; the absolute
magnitudes are not.** Calibrating those ranges against measured pool volatility
is the highest-value follow-up.

## Layout

| Path | Contents |
|:--|:--|
| `harness.py` | parameter construction, term decomposition, the four bridges, provenance |
| `studies.py` | the fourteen studies (decomposition, Sobol × 3 boxes, elasticity, ablation, λ × 3, convergence, scenarios, equivalence) |
| `run_study.py` | driver; writes `results/*.csv` + `manifest.json` |
| `sensitivity.yaml` | every constant, each with a provenance tag |
| `test_harness.py` | 24 tests, including regressions pinning the bridge blind spots, the model-code pin, cross-reference integrity, and that the manuscript splice is additive and idempotent |
| `make_fig12/13.py` | Fig. 12 (risk families) and Fig. 13 (parameter sensitivity) |
| `make_tables.py` | the five `table*` floats (Tables IV–VIII) |
| `make_figures_tex.py` | the two `figure*` floats, captions and labels |
| `make_subsection.py` | Section VI-D in LaTeX and Markdown, numbers interpolated from `results/` |
| `make_standalone.py` | minimal IEEEtran wrapper — compile harness, not a deliverable |
| `build_pdf.sh` | regenerate everything and compile; fails on overfull boxes or dangling refs |
| `integrate.py` | splice the generated material into the TNSM `main.tex`; asserts the edit is additive |
| `figure_style_local.py` | self-contained plot style, so figures build from a clean checkout |
| `INTEGRATION.md` | how to paste the generated `.tex` into the manuscript |
| `AUDIT.md` | independent re-derivation of every number, and what compiling surfaced |

`manifest.json` records the commit, seed, trial count and library versions of
the run that produced the CSVs.

## Provenance of the numbers in the paper

No numeral in `tables/section_vi_d.tex` is typed by hand — all are interpolated
from `results/*.csv` by `make_subsection.py`, so prose and tables cannot drift
apart. `make_subsection.py` also asserts the rank-stability claim it makes about
the leading four parameters, and fails rather than printing a stale claim.

The metric implemented here reproduces the reference implementation on `main`
exactly at all tested parameter points (`main_equivalence.csv`, maximum absolute
difference 0).
