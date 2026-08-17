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
- Comparison against simulation is a comparison against one model of execution,
  not against realised arbitrage outcomes.

## Resolved after the audit: the LaTeX now compiles

The caveat that no LaTeX toolchain was available — so the generated `.tex` was
validated structurally but never compiled — no longer holds. `analysis/build_pdf.sh`
regenerates the prose, figure floats and tables and compiles them inside a
minimal IEEEtran wrapper (`make_standalone.py`), failing on any overfull box or
undefined reference. Current state: **0 errors, 0 overfull boxes, 0 undefined
references**, 5 pages.

Compiling surfaced three layout defects that structural validation could not
see, all now fixed:

1. **Both figures were orphaned.** The subsection referred to them in prose only
   ("the regime-dependence figure"); no float carried a label and no
   `\includegraphics` existed anywhere. `make_figures_tex.py` now emits the two
   `figure*` floats and the prose routes through `Fig.~\ref` hooks.
   Pinned by `test_figure_labels_resolve`.
2. **Every table overflowed the IEEE column**, the widest by 190 pt, clipping
   the provenance table's Note column mid-word. All five are now `table*`
   (double-column) and the prose columns carry `p{}` wrap specs.
3. **Both figures were rendered at half their design width.** They are built at
   7.16 in — IEEE *double*-column — but were emitted at `\columnwidth`, which
   made axis labels unreadable. Now `figure*` at `\textwidth`.

The required preamble is exactly `booktabs`, `threeparttable` and `graphicx`,
verified by compiling with nothing else loaded beyond `IEEEtran`; `amsmath` is
not needed. See `INTEGRATION.md`.

## Integration into the real manuscript

The manuscript source arrived after the above, so the placement question the
previous paragraph left open is now answered by measurement rather than left as
a caveat. `analysis/integrate.py` splices the generated material into `main.tex`
and the result compiles: **17 pages, 0 undefined references, 3 overfull boxes —
byte-for-byte the same 3 the untouched manuscript already produces.** All 71
subsection numerals and 228 table numerals are identical to the committed
generated files.

Every assumption the generated files were built on held: 11 existing figures and
3 existing tables, so the new floats resolve to Figs. 12–13 and Tables IV–VIII;
no numbered display equations (all four `align` environments carry `\nonumber`
on every line), so descriptive references were correct; and the notation matches
the paper's own (`$T$`, `$T_2$`, `$\sigma_k$`, `$\tau$`, `$p_e$`, `$\lambda_j$`,
`$K_1$`, `$K_2$`).

Integration surfaced four defects. One was mine:

- **Seven double-column floats issued after the prose overflowed LaTeX's float
  queue** and were deferred past `\section{Conclusions}`, printing among the
  references with Conclusions stranded on page 13. Fixed by declaring the float
  files before the prose and widening the placement specifier from `[t]` to
  `[!tbp]`; floats now land on pages 13–15, ahead of Conclusions on 16.

Three are pre-existing in the author's source, each found by compiling the
**unmodified** manuscript, and each fatal on its own:

- `\usepackage{pst-plot}` — loaded but never used (no `\ps*` command appears
  anywhere); absent from modern minimal TeX distributions, so the build dies at
  the `\usepackage` line.
- `txfonts` loaded before `amsmath` — both define `\iint`; `amsmath` aborts with
  "Command `\iint` already defined".
- A bare `&` in `arbitrage_bib.bib` line 431, which BibTeX copies into the
  `.bbl` where it is an alignment tab.

`integrate.py --fix-preamble` repairs all three and reports each one; the
splice itself is verified additive (float counts, all 54 citations and all 30
original labels compared before and after, and every original line required to
survive verbatim) and is idempotent. Both properties are pinned by tests.

One symbol was added to the manuscript's notation table: `$V/D$`, trade size as
a fraction of pool depth. It is the only symbol the new subsection introduces
that the paper does not already define — the existing model writes slippage as
`$f_k(V)$` with no explicit depth symbol.

What this still does **not** establish: that placement holds with the real
figure data. The 28 CSVs under `Main/Graphs_CSV/` were not supplied, so the
compile used placeholders with correct column names and date-typed x values.
Figs. 4–8 are therefore trivially short in the proof PDF and the true page
breaks will differ.
