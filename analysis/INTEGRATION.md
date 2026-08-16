# Integrating Section VI-D into the manuscript

Everything below is generated. Do not hand-edit the `.tex` files in
`analysis/tables/` — edit the generator and re-run, or the numbers in the prose
will drift away from the tables. `bash analysis/build_pdf.sh` regenerates all of
it and compiles a proof PDF.

## What to paste

Three generated files, in this order, inside your Section VI:

| File | What it is | Where it goes |
|---|---|---|
| `tables/section_vi_d.tex` | The subsection body, opening with its own `\subsection{...}` | Inside Section VI, after your last existing subsection |
| `tables/figures_xii_xiii.tex` | The two `figure*` floats (Figs. 12–13) | Anywhere after the subsection; LaTeX places them |
| `tables/tables_iv_vi.tex` | The five `table*` floats (Tables IV–VIII) | Same |

Either `\input{}` them or paste the contents. `\input` is safer: re-running the
generators then updates the manuscript with no further action.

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

`build_pdf.sh` compiles the generated LaTeX inside a minimal IEEEtran wrapper
and fails on any overfull box or undefined reference. That establishes the
markup is valid and the floats fit. It does **not** establish that the floats
land in a good position in *your* document — float placement depends on
surrounding text. Check the figures and tables have not drifted pages away from
the subsection after you integrate.

The standalone wrapper (`make_standalone.py`, `tables/standalone.tex`,
`tables/standalone.pdf`) is scaffolding for exactly that proof. It is not part
of the paper; do not paste it.
