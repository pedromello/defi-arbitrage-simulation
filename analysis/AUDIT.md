# Audit note — reproduction of the Section VI-D study

Performed on a **clean clone of `origin/xchain-risk-pipeline` at commit
`8232b65`**, in a fresh directory, with no state carried over from the session
that produced the committed results.

## What was checked

| Check | Result |
|:--|:--|
| Test suite from clean checkout | 19 passed (20 after this audit's addition) |
| Full pipeline re-run | 14 tables in 88s |
| `results/*.csv` vs committed | **14 of 14 byte-identical** |
| `tables/*.tex`, `*.md` vs committed | **3 of 3 byte-identical** |
| Figures rebuilt | both render from clean checkout |
| Prose numerals re-derived from CSVs | **31 of 31 verified** |
| Unaccounted decimals in prose | **0** |
| README quantitative claims | 10 of 10 verified |
| Equivalence with reference implementation | max abs difference 0.0 |

The numeral audit re-derived each quoted value directly from the regenerated
CSVs rather than re-running the generator, so it is an independent check on the
generator rather than a restatement of it.

## One defect found and fixed

`manifest.json` reported `commit_matches_pin: false` on the reproduction run.
The manifest compared `HEAD`'s SHA against the pinned commit, so the flag
flipped to false the moment the analysis tree was itself committed — reporting
model drift where none had occurred. Left alone it would have read as a
reproducibility failure in the paper's provenance record.

The pin's actual purpose is to assert that the *model* code is unchanged since
the commit the study was validated against. The manifest now compares the git
tree hash of `xchain_risk/`, which is that claim directly:

```
model_dir                  xchain_risk
model_tree_sha             f5067a2331112e2fa4ec6970eff017ab99bdf766
model_unchanged_since_pin  True
```

`test_pin_tracks_model_code_not_head_sha` pins the fix, asserting both that the
old key is gone and that the model tree still matches the pin.

Re-running after the fix left all 14 CSVs byte-identical, so the change affects
provenance metadata only and no reported result.

## Standing caveats (unchanged by this audit)

- Volatility and hazard ranges in `sensitivity.yaml` are **assumed, not
  measured**. Ordering of terms and regimes is robust; absolute magnitudes are
  not.
- No LaTeX toolchain was available, so `tables_iv_vi.tex` and
  `section_vi_d.tex` are validated structurally (column counts against each
  `tabular` spec, brace and math balance, reference integrity, footnote markers)
  but **have not been compiled**. One `pdflatex` pass is still required;
  `booktabs` and `threeparttable` are needed in the preamble.
- Comparison against simulation is a comparison against one model of execution,
  not against realised arbitrage outcomes.
