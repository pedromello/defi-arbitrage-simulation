#!/usr/bin/env python3
r"""Splice the generated Section VI-D material into the TNSM manuscript.

    python analysis/integrate.py <main.tex in> <main.tex out> [tables dir]

This is a SCRIPT, not a hand-edit, for the same reason the prose and tables are
generated: when the study is re-run the manuscript can be rebuilt from the
pristine source in one command, and the diff is auditable.  Hand-edits to
main.tex would silently drift from results/.

What it does, all idempotent and all asserted:

  1. Adds the three preamble packages the generated files need (booktabs,
     threeparttable, graphicx) -- graphicx is already present in the manuscript,
     so in practice only two are inserted.
  2. Adds $V/D$ to the manuscript's notation table.  This is the ONE symbol the
     new subsection introduces that the paper does not already define; the
     existing risk model writes slippage as $f_k(V)$ with no explicit depth
     symbol.  Leaving it undefined would be a reviewer catch.
  3. Inserts the subsection, figure floats and table floats at the end of the
     risk section, immediately before \section{Conclusions...}.

It does NOT touch any existing sentence, float, equation or citation.  A
verification pass at the end asserts exactly that.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# The packages the generated .tex needs.  Verified minimal by compiling the
# standalone wrapper with nothing else beyond IEEEtran (see INTEGRATION.md).
REQUIRED_PKGS = [
    ("booktabs", r"\usepackage{booktabs}"),
    ("threeparttable", r"\usepackage[flushleft]{threeparttable}"),
    ("graphicx", r"\usepackage{graphicx}"),
]

# The one new symbol.  Row matches the manuscript table's `|cl|` two-column
# format exactly -- see \label{table:notations}.
VD_ROW = r"$V/D$ & Trade size as a fraction of pool depth \\"

GENERATED = ["section_vi_d.tex", "figures_xii_xiii.tex", "tables_iv_vi.tex"]


def add_packages(doc: str) -> tuple[str, list[str]]:
    """Insert missing packages after the last existing \\usepackage line."""
    added = []
    for name, line in REQUIRED_PKGS:
        # Only look at uncommented lines: the manuscript comments out a
        # \documentclass, and could plausibly comment out a package too.
        if re.search(r"^[^%\n]*\\usepackage(?:\[[^\]]*\])?\{[^}]*\b" + name + r"\b",
                     doc, re.M):
            continue
        added.append(name)
        last = None
        for m in re.finditer(r"^[^%\n]*\\usepackage(?:\[[^\]]*\])?\{[^}]*\}.*$", doc, re.M):
            last = m
        assert last is not None, "no \\usepackage line found to anchor insertion"
        doc = doc[:last.end()] + "\n" + line + doc[last.end():]
    return doc, added


def apply_compat_fixes(doc: str) -> list[str]:
    """Pre-existing preamble problems that stop main.tex compiling AT ALL.

    Both were found by compiling the UNMODIFIED manuscript, so neither is
    caused by the Section VI-D material.  They are applied only with
    --fix-preamble, because they touch the author's own preamble.
    """
    fixes = []
    # (1) pst-plot is loaded but never used -- no \ps* command appears in the
    #     document.  It is a PSTricks package absent from modern minimal TeX
    #     distributions (tectonic's bundle has no pst-plot.sty), so the build
    #     dies at the \usepackage line.
    if re.search(r"^[^%\n]*\\usepackage\{pst-plot\}", doc, re.M):
        doc = re.sub(r"^([^%\n]*)\\usepackage\{pst-plot\}",
                     r"\1%\\usepackage{pst-plot}  % COMPAT: loaded but unused; "
                     r"absent from minimal TeX distributions",
                     doc, count=1, flags=re.M)
        fixes.append("commented out unused pst-plot")

    # (2) txfonts is loaded BEFORE amsmath; both define \iint, and amsmath
    #     errors with "Command \iint already defined".  Loading amsmath first
    #     is the standard resolution.
    tx = re.search(r"^[^%\n]*\\usepackage\{txfonts\}[ \t]*\n", doc, re.M)
    am = re.search(r"^[^%\n]*\\usepackage\{amsmath\}[ \t]*\n", doc, re.M)
    if tx and am and tx.start() < am.start():
        doc = doc[:tx.start()] + doc[tx.end():]
        am = re.search(r"^[^%\n]*\\usepackage\{amsmath\}[ \t]*\n", doc, re.M)
        doc = (doc[:am.end()]
               + "\\usepackage{txfonts}   % COMPAT: must follow amsmath "
                 "(both define \\iint)\n"
               + doc[am.end():])
        fixes.append("moved txfonts after amsmath")

    # (3) The five double-column figure* floats (Figs. 4-8) are placed [t!]
    #     at height=0.65*/0.63*\axisdefaultheight.  The "!" disables LaTeX's
    #     rule reserving >=20% of a page for text, so two of these tall
    #     floats stack and produce two float-only pages (measured: pages 7-8
    #     of the unmodified PDF have ~950 chars of body text against a
    #     ~5000-5700 char norm).  Simply dropping "!" (allowing [tb]) removes
    #     the float-only pages but roughly triples the distance between each
    #     figure and the paragraph that first cites it (measured total
    #     |page(float) - page(citation)| across Figs 4-11: 8 -> 22).
    #     Shrinking height to 0.5 keeps the author's own [t!] placement AND
    #     removes the float-only pages, with citation distance unchanged (8).
    n_h = len(re.findall(r"height\s*=\s*0\.6[0-9]?\*\\axisdefaultheight", doc))
    if n_h:
        doc = re.sub(r"height\s*=\s*0\.6[0-9]?\*\\axisdefaultheight",
                     "height=0.5*\\\\axisdefaultheight", doc)
        fixes.append(f"shrank {n_h} figure* plot heights 0.6x/0.65x -> 0.5x "
                     "(removes 2 float-only pages, keeps [t!] and citation distance)")

    # (4) Table III (table:notations) has no width control on its |cl| tabular
    #     and produces a 33pt overfull hbox that overlaps the next paragraph
    #     -- present in the unmodified manuscript, independent of anything
    #     this script inserts.  The author already wrote the fix and
    #     commented it out: \resizebox{0.82\columnwidth}{!}{...}.  Activating
    #     it (at \columnwidth, since 0.82x still overflowed after the V/D
    #     row was added) clears the overfull box entirely.
    resize_open = "%\\resizebox{0.82 \\columnwidth}{!}{"
    if resize_open in doc:
        i = doc.index(resize_open)
        doc = doc[:i] + "\\resizebox{\\columnwidth}{!}{" + doc[i+len(resize_open):]
        j = doc.index("%}", i)
        doc = doc[:j] + "}" + doc[j+2:]
        fixes.append("activated Table III's own commented-out \\resizebox "
                     "(at full columnwidth) to clear its overfull hbox")
    return doc, fixes


def fix_bib(path: Path) -> list[str]:
    """Escape bare '&' in .bib fields -- BibTeX passes them through to TeX,
    where they are alignment tabs and abort the run ("Misplaced alignment tab
    character &" in the generated .bbl).  Pre-existing; not caused by this
    splice.  Rewrites in place; a no-op when already clean.
    """
    txt = path.read_text(encoding="utf8")
    out, hits = [], []
    for i, line in enumerate(txt.split("\n"), 1):
        if re.search(r"(?<!\\)&", line):
            hits.append(f"line {i}")
            line = re.sub(r"(?<!\\)&", r"\\&", line)
        out.append(line)
    if hits:
        path.write_text("\n".join(out), encoding="utf8")
    return hits


def add_notation_row(doc: str) -> tuple[str, bool]:
    """Add the $V/D$ row to the notation table, before the closing \\hline."""
    if "$V/D$" in doc:
        return doc, False
    i = doc.index(r"\label{table:notations}")
    # Walk back to the table's final \hline (the one closing the body).
    body_start = doc.rindex(r"\begin{tabular}", 0, i)
    close = doc.rindex(r"\hline", body_start, i)
    # Anchor on p_e's row so the new symbol lands with the other scalars.
    pe = doc.rindex(r"$p_e$", body_start, close)
    eol = doc.index("\n", doc.index(r"\\", pe))
    return doc[:eol + 1] + VD_ROW + "\n" + doc[eol + 1:], True


def float_order(subsection: str, tables: Path) -> list[list[str]]:
    """Return, per subsection paragraph, the float labels to declare before it.

    A float is placed immediately before the FIRST paragraph that refers to it,
    which is both what a reader wants (the float lands on the page where it is
    discussed, or the one after) and what IEEE numbering requires (floats are
    numbered in order of first citation).  Figures and tables are numbered from
    independent counters, so interleaving them is safe.

    One float, tab:scenarios, is never cited by the prose -- it is cited from a
    note inside the risk-family composition table.  It is attached to whichever
    paragraph first cites the float that cites IT, so it still lands near its
    only mention rather than being orphaned at the end.
    """
    paras = subsection.split("\n\n")
    available = {}
    for p in sorted(tables.glob("float_*.tex")):
        label = re.search(r"\\label\{([^}]*)\}", p.read_text()).group(1)
        available[label] = p.name

    # Which floats does each float's own body cite?  (Notes cross-reference.)
    cited_by_float = {}
    for label, fname in available.items():
        body = (tables / fname).read_text()
        cited_by_float[label] = [r for r in re.findall(r"\\ref\{([^}]*)\}", body)
                                 if r in available and r != label]

    placement, placed = [], set()
    for p in paras:
        here = []
        for label in re.findall(r"\\ref\{([^}]*)\}", p):
            if label in available and label not in placed:
                here.append(label)
                placed.add(label)
                # Pull in floats referenced only from this float's own notes.
                for dep in cited_by_float[label]:
                    if dep not in placed:
                        here.append(dep)
                        placed.add(dep)
        placement.append(here)

    orphans = [l for l in available if l not in placed]
    assert not orphans, f"floats never referenced, would be orphaned: {orphans}"
    return placement


def insert_material(doc: str, tables: Path) -> str:
    """Insert the subsection, with each float declared next to its discussion."""
    marker = r"\section{Conclusions"
    assert marker in doc, "could not find the Conclusions section to insert before"
    at = doc.index(marker)

    for f in GENERATED:
        assert (tables / f).exists(), f"missing generated file: {tables / f}"

    subsection = (tables / "section_vi_d.tex").read_text(encoding="utf8")
    paras = subsection.split("\n\n")
    placement = float_order(subsection, tables)

    header = [
        "",
        "% ---------------------------------------------------------------",
        "% Section VI-D: sensitivity study of the risk metric.",
        "% GENERATED -- do not edit here.  Rebuild with:",
        "%     python analysis/run_study.py --out analysis/results",
        "%     bash   analysis/build_pdf.sh",
        "%     python analysis/integrate.py main.tex main_new.tex --fix-preamble",
        "% Every numeral is interpolated from analysis/results/*.csv, so editing",
        "% this text by hand would break the guarantee that prose and tables",
        "% cannot disagree with the data.",
        "%",
        "% Each float is declared immediately BEFORE the paragraph that first",
        "% discusses it.  Two reasons, both measured rather than assumed:",
        "%   - Reader: the float lands on the page of its discussion or the",
        "%     next, instead of pages away.",
        "%   - Mechanical: seven double-column floats issued from a single",
        "%     point overflow LaTeX's float queue and are deferred past",
        "%     \\section{Conclusions}, printing among the references.",
        "% Declaring a float before its paragraph (not after) matters: [!tbp]",
        "% can then use the top of the current page, so the float cannot",
        "% precede its own first mention in the printed output.",
        "% ---------------------------------------------------------------",
    ]

    out = ["\n".join(header)]
    for para, floats_here in zip(paras, placement):
        for label in floats_here:
            out.append("\\input{float_%s}" % label.replace(":", "_"))
        out.append(para)
    out += ["", ""]
    return doc[:at] + "\n\n".join(out) + doc[at:]


def verify(orig: str, new: str) -> dict:
    """Assert the splice is purely additive to the manuscript's own content."""
    def floats(t):
        t = re.sub(r"(?<!\\)%.*", "", t)
        return {e: len(re.findall(r"\\begin\{" + e.replace("*", r"\*") + r"\}", t))
                for e in ("figure", "figure*", "table", "table*", "align", "algorithm")}

    def cites(t):
        out = []
        for m in re.finditer(r"\\cite[tp]?\{([^}]*)\}", t):
            out += [k.strip() for k in m.group(1).split(",")]
        return sorted(out)

    def labels(t):
        return sorted(re.findall(r"\\label\{(.*?)\}", re.sub(r"(?<!\\)%.*", "", t)))

    fo, fn = floats(orig), floats(new)
    assert fo == fn, f"float counts changed in main.tex body: {fo} -> {fn}"
    assert cites(orig) == cites(new), "citations changed"
    lo, ln = labels(orig), labels(new)
    assert lo == ln, f"labels changed: {set(ln) ^ set(lo)}"

    # Every original line must survive verbatim, EXCEPT the at most two
    # preamble lines the compat fixes deliberately rewrite.  Anything else
    # going missing means the splice damaged the author's text.
    newlines = set(new.splitlines())
    missing = [l for l in orig.splitlines() if l.strip() and l not in newlines]
    allowed = re.compile(
        r"\\usepackage\{(pst-plot|txfonts)\}"          # fix (2): reordered
        r"|height\s*=\s*0\.6[0-9]?\*\\axisdefaultheight"  # fix (3): shrunk to 0.5x
        r"|^%\\resizebox\{0\.82 \\columnwidth\}\{!\}\{$"  # fix (4): activated
        r"|^%\}$"                                          # fix (4): its closer
    )
    unexpected = [l for l in missing if not allowed.search(l)]
    assert not unexpected, \
        f"{len(unexpected)} original lines lost, e.g. {unexpected[:3]}"
    return {"floats": fn, "citations": len(cites(new)), "labels": len(ln),
            "lines_rewritten_by_compat": len(missing)}


def build(src: Path, dst: Path, tables: Path, fix_preamble: bool = False) -> dict:
    doc = src.read_text(encoding="utf8")
    orig = doc
    fixes, bibhits = [], []
    if fix_preamble:
        doc, fixes = apply_compat_fixes(doc)
        for b in sorted(src.parent.glob("*.bib")):
            bibhits += [f"{b.name}:{h}" for h in fix_bib(b)]
    doc, pkgs = add_packages(doc)
    doc, vd = add_notation_row(doc)
    doc = insert_material(doc, tables)
    stats = verify(orig, doc)
    dst.write_text(doc, encoding="utf8")
    stats.update({"packages_added": pkgs, "notation_row_added": vd,
                  "compat_fixes": fixes or "(none; pass --fix-preamble)",
                  "bib_ampersands_escaped": bibhits or "(none)",
                  "bytes": len(doc), "grew_by": len(doc) - len(orig)})
    return stats


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    fix = "--fix-preamble" in sys.argv
    s = Path(a[0]) if len(a) > 0 else Path("main.tex")
    d = Path(a[1]) if len(a) > 1 else Path("main_new.tex")
    t = Path(a[2]) if len(a) > 2 else Path(__file__).parent / "tables"
    for k, v in build(s, d, t, fix).items():
        print(f"{k}: {v}")
