#!/usr/bin/env bash
# Regenerate the Section VI-D LaTeX and compile the standalone proof PDF.
#
# The standalone document is a compile harness, not a deliverable: it wraps the
# same three generated files the manuscript will \input{} in a minimal IEEEtran
# document.  Its purpose is to prove the generated LaTeX compiles -- structural
# validation (column counts, brace balance, reference integrity) cannot.
#
# Requires a LaTeX engine with IEEEtran, booktabs, threeparttable and graphicx.
# Verified with tectonic 0.15 (which fetches packages on first run) and with
# any TeX Live that carries IEEEtran.
#
# Usage:  bash analysis/build_pdf.sh [engine]
#         engine defaults to `tectonic -X compile`; pass "pdflatex" to use that.
set -euo pipefail

cd "$(dirname "$0")"
ENGINE="${1:-tectonic}"
OUT="tables"

# The generators need pandas; the LaTeX engine may live in a different
# environment.  Check both up front rather than half-building: a generator that
# fails while a stale .tex remains on disk would compile the OLD text and look
# like success.
python -c "import pandas" 2>/dev/null || {
  echo "FAIL: python has no pandas -- the table/prose generators cannot run." >&2
  echo "      Run the generators in the analysis environment, then compile." >&2
  exit 1; }
command -v "${ENGINE%% *}" >/dev/null || {
  echo "FAIL: LaTeX engine '$ENGINE' not on PATH." >&2; exit 1; }

python make_subsection.py   "$OUT"
python make_figures_tex.py  "$OUT"
python make_tables.py       "$OUT"
python make_standalone.py   "$OUT"

# graphics are referenced as figures/<stem>.pdf relative to the .tex; the
# symlink keeps a single copy of each figure in analysis/figures/.
[ -e "$OUT/figures" ] || ln -s ../figures "$OUT/figures"

cd "$OUT"
if [ "$ENGINE" = "pdflatex" ]; then
  pdflatex -interaction=nonstopmode -halt-on-error standalone.tex >/dev/null
  pdflatex -interaction=nonstopmode -halt-on-error standalone.tex >/dev/null
else
  tectonic -X compile standalone.tex --outdir . --keep-logs
fi

# Fail loudly on the defects that matter: any overfull box means a table or
# figure is wider than the IEEE column and will be clipped in the manuscript.
if grep -qE "Overfull" standalone.log; then
  echo "FAIL: overfull hbox -- a float exceeds the text width" >&2
  grep -E "Overfull" standalone.log | head >&2
  exit 1
fi
if grep -qE "Reference .* undefined" standalone.log; then
  echo "FAIL: undefined cross-reference" >&2
  exit 1
fi
echo "OK: standalone.pdf built, no overfull boxes, all references resolved"
