# Integrating Section VI-D into the manuscript

Everything below is generated. Do not hand-edit the `.tex` files in
`analysis/tables/` — edit the generator and re-run, or the numbers in the prose
will drift away from the tables. `bash analysis/build_pdf.sh` regenerates all of
it and compiles a proof PDF.

## Do it with the script

```bash
python analysis/integrate.py main.tex main_new.tex analysis/tables --fix-preamble
```

This has been run against your real `main.tex` and the result compiles: **17
pages, 0 undefined references, 3 overfull boxes — the same 3 the untouched
manuscript already has.** The script is idempotent, so re-run it after every
study re-run instead of hand-editing.

It makes exactly four changes, and asserts it made no others (float counts, all
54 citations and all 30 original labels are compared before and after, and every
original line must survive verbatim):

1. Adds `booktabs` and `threeparttable` to the preamble (`graphicx` is already there).
2. Adds one row to your notation table — `$V/D$`, trade size as a fraction of
   pool depth. It is the only symbol the new subsection introduces that the paper
   does not already define; your risk model writes slippage as $f_k(V)$ with no
   explicit depth symbol.
3. `\input`s the three generated files at the end of Section VI, immediately
   before `\section{Conclusions}`.
4. With `--fix-preamble`, three pre-existing build blockers — see below.

If you would rather paste by hand, the three files are `tables/section_vi_d.tex`
(the subsection, opening with its own `\subsection{...}`),
`tables/figures_xii_xiii.tex` (Figs. 12–13) and `tables/tables_iv_vi.tex`
(Tables IV–VIII). **Declare the two float files *before* the prose.** Seven
double-column floats issued after the text overflow LaTeX's float queue and get
deferred past `\section{Conclusions}` into the references — that is measured
behaviour in your document, not a hypothetical.

## Three pre-existing problems in your source

Found by compiling your **unmodified** `main.tex`; none is caused by this
material. `--fix-preamble` repairs all three, and each is a one-line change you
may prefer to make yourself.

| Problem | Effect | Fix applied |
|---|---|---|
| `\usepackage{pst-plot}` | Build dies immediately: `pst-plot.sty` is absent from modern minimal TeX distributions. No `\ps*` command appears anywhere in the document — the package is loaded but unused. | Commented out |
| `txfonts` loaded before `amsmath` | `LaTeX Error: Command \iint already defined` | `txfonts` moved to after `amsmath` |
| Bare `&` in `arbitrage_bib.bib` line 431 (a title containing "Share & Industry Analysis") | BibTeX copies it into the `.bbl`, where it is an alignment tab: `Misplaced alignment tab character &` | Escaped to `\&` |

The third is worth fixing in your master `.bib` regardless — it will break any
build that regenerates the bibliography.

## A note on the figure data

Your manuscript plots 28 CSVs under `Main/Graphs_CSV/` that were not included
with the source. To prove the integration compiles end-to-end I generated
placeholder files with the right column names and date-typed x values; Figs. 4–8
in the proof PDF are therefore meaningless straight lines. **Delete the `Main/`
tree from the build directory and use your own data** — nothing in Section VI-D
depends on it.

## Preamble requirements

The generated files use these three packages, and only these. Add any you do not
already load:

```latex
\usepackage{booktabs}                    % \toprule \midrule \cmidrule \bottomrule
\usepackage[flushleft]{threeparttable}   % table notes with \tnote markers
\usepackage{graphicx}                    % \includegraphics
```

Verified by compiling with nothing else loaded beyond `IEEEtran` — `amsmath` is
*not* required (the inline math the tables emit is plain TeX), so nothing breaks
if your preamble omits it.

Copy `analysis/figures/fig12_risk_families.pdf` and
`fig13_parameter_sensitivity.pdf` next to your manuscript source, and adjust the
`figures/` prefix in `figures_xii_xiii.tex` if your graphics live elsewhere
(`make_figures_tex.build(outdir, graphics_dir="...")` sets it).

## Numbering

The generated files assume the manuscript's **last figure is Fig. 11** and its
**last table is Table III**, so the new floats become Figs. 12–13 and Tables
IV–VIII. LaTeX assigns the numerals from float order, so if you insert the
subsection elsewhere the numbers change automatically — but the *captions* and
the prose refer to floats only through `\ref`, so nothing needs editing.

Both figures are **double-column** (`figure*`, built at 7.16 in). All five
tables are `table*` for the same reason: at single-column width the widest
overflowed by 190 pt and clipped its cells.

## Cross-references

The subsection uses these labels; all are defined in the files above.

- `fig:risk_families`, `fig:parameter_sensitivity`
- `tab:risk_family_composition`, `tab:parameter_sensitivity`,
  `tab:term_agreement`, `tab:study_config`, `tab:scenarios`

It references **no equations**. The manuscript numbers no display equations, so
references to the risk metric and its terms are descriptive in prose
("the non-atomicity term"). If you later number the metric's defining equation,
add a `\label` to it and the phrases can become `\eqref`s — search
`make_subsection.py` for `TEX = dict(` and add a key there.

## What the compile proves, and what it does not

Two compiles back this material. `build_pdf.sh` compiles the generated LaTeX in
a minimal IEEEtran wrapper, failing on any overfull box or undefined reference —
that establishes the markup is valid and the floats fit. `integrate.py` against
your real `main.tex` establishes the stronger claim: it integrates into *this*
document without disturbing it.

Measured in your manuscript (17 pages total): Section VI starts on page 10, the
seven new floats land on pages 13–15, and Conclusions follows on page 16 — so
nothing drifts past the end of the paper. Float numbering resolves exactly as
designed (Figs. 12–13, Tables IV–VIII).

That ordering was not free. With the floats declared *after* the prose, they
were deferred to pages 14–17 and printed among the references, with Conclusions
stranded on 13.

What it still does **not** establish: that placement stays good once your real
figure data is restored. The placeholder CSVs make Figs. 4–8 trivially short,
so your true page breaks will differ and the floats may settle elsewhere. Give
Section VI-D a look after the first real build.

The standalone wrapper (`make_standalone.py`, `tables/standalone.tex`,
`tables/standalone.pdf`) is scaffolding for exactly that proof. It is not part
of the paper; do not paste it.
