"""Tests that guard the study's own claims.

Run:  python -m pytest analysis/test_harness.py -q
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from harness import (BOX_KEYS, BRIDGES, TERMS, baseline_params, decay_from_pnl,
                     decay_metrics, load_config, main_branch_rcc,
                     main_equivalence_table, manifest, params_from_box,
                     simulate_metrics, simulate_pnl, term_values)
from xchain_risk.model import risk

CFG = load_config(Path(__file__).parent / "sensitivity.yaml")
TABLES = Path(__file__).parent / "tables"


def test_baseline_reproduces_published_value():
    """The pinned baseline still gives the R quoted in the write-up."""
    assert term_values(baseline_params(CFG["baseline"]))["R"] == pytest.approx(0.411764, abs=5e-7)


def test_terms_sum_to_total():
    """The six-term decomposition is exhaustive: no risk is unaccounted for."""
    tv = term_values(baseline_params(CFG["baseline"]))
    assert sum(tv[t] for t in TERMS) == pytest.approx(tv["R"], abs=1e-12)


def test_group_identity():
    """R_C + R_CC == R, and each group is the sum of its own terms."""
    tv = term_values(baseline_params(CFG["baseline"]))
    assert tv["R_C"] + tv["R_CC"] == pytest.approx(tv["R"], abs=1e-12)
    assert sum(tv[t] for t in TERMS if t.endswith("_C")) == pytest.approx(tv["R_C"], abs=1e-12)
    assert sum(tv[t] for t in TERMS if t.endswith("_CC")) == pytest.approx(tv["R_CC"], abs=1e-12)


def test_main_branch_equivalence():
    """The pipeline reproduces the original main-branch R_cc exactly.

    This is the claim that lets the study use the refactored branch without
    changing what the paper reports.
    """
    df = main_equivalence_table(CFG)
    assert len(df) == len(CFG["main_equivalence"]["points"])
    assert df["abs_difference"].max() == 0.0


def test_t2_constraint_holds_across_box():
    """Every point the sampler can generate satisfies T2 >= T."""
    rng = np.random.default_rng(0)
    lo = np.array([CFG["box"][k][0] for k in BOX_KEYS])
    hi = np.array([CFG["box"][k][1] for k in BOX_KEYS])
    for x in lo + rng.random((256, len(BOX_KEYS))) * (hi - lo):
        p = params_from_box(x, CFG["baseline"])
        assert p.T2 >= p.T


def test_monotone_in_each_risk_driver():
    """R increases in every parameter that should raise risk."""
    base = baseline_params(CFG["baseline"])
    R0 = risk(base).R
    for field, bump in [("T", 1.5), ("tau", 1.5), ("p_e", 1.5), ("depth_ratio", 1.5)]:
        up = replace(base, **{field: getattr(base, field) * bump})
        assert risk(up).R > R0, f"R did not increase with {field}"
    up_sig = replace(base, sigma=[s * 1.5 for s in np.atleast_1d(base.sigma).tolist()
                                  * (base.K1 + base.K2)][: base.K1 + base.K2])
    assert risk(up_sig).R > R0


def test_decay_bridge_inverts_definition():
    """decay_from_pnl inverts  net = (1-R)*G  exactly."""
    G = 100.0
    for R in (0.0, 0.25, 0.5, 0.9):
        pnl = np.full(1000, (1.0 - R) * G)
        assert decay_from_pnl(pnl, G) == pytest.approx(R, abs=1e-12)


def test_zero_risk_parameters_give_zero_R():
    """With every hazard switched off, the formula charges nothing."""
    p = baseline_params({**CFG["baseline"], "sigma": 0.0, "depth_ratio": 0.0,
                         "tau": 0.0, "p_e": 0.0})
    assert risk(p).R == pytest.approx(0.0, abs=1e-12)


def test_lambda_scaling_is_linear():
    """Doubling a lambda doubles exactly its own group, leaving others fixed."""
    base = baseline_params(CFG["baseline"])
    r0 = risk(base)
    r1 = risk(replace(base, l1=2.0))
    assert r1.price_C == pytest.approx(2 * r0.price_C, rel=1e-12)
    assert r1.price_CC == pytest.approx(2 * r0.price_CC, rel=1e-12)
    assert r1.slippage_C == pytest.approx(r0.slippage_C, rel=1e-12)
    assert r1.competition_C == pytest.approx(r0.competition_C, rel=1e-12)
    assert r1.atomicity_CC == pytest.approx(r0.atomicity_CC, rel=1e-12)


def test_config_constants_are_tagged():
    """Every baseline/box constant carries a [measured] or [assumed] tag, so no
    number enters the paper without its provenance stated."""
    text = (Path(__file__).parent / "sensitivity.yaml").read_text()
    in_section, untagged = False, []
    for line in text.splitlines():
        if line.startswith(("baseline:", "box:")):
            in_section = True
            continue
        if line and not line[0].isspace() and not line.startswith("#"):
            in_section = False
        if in_section and ":" in line and not line.strip().startswith("#"):
            if "[measured]" not in line and "[assumed]" not in line and "vol_time_exp" not in line:
                untagged.append(line.strip())
    assert not untagged, f"untagged constants: {untagged}"


def test_expected_bridge_is_blind_to_volatility():
    """Regression guard for the finding that shaped this study.

    The simulator draws price drift from a ZERO-MEAN normal, so the paper's
    literal metric (1 - E[PnL]/G) cannot register the volatility terms: zeroing
    sigma leaves it unchanged.  If this ever fails, the simulator's price
    mechanism changed and every drift-term conclusion must be recomputed.
    """
    p = baseline_params(CFG["baseline"])
    p0 = replace(p, sigma=[0.0] * (p.K1 + p.K2))
    m_on = simulate_metrics(p, CFG, n_trials=40000, seed=1)
    m_off = simulate_metrics(p0, CFG, n_trials=40000, seed=1)
    assert abs(m_on["expected"] - m_off["expected"]) < 1e-3


def test_unconditional_dispersion_is_jump_dominated():
    """Measured, not assumed: >95% of PnL variance at baseline comes from the
    discrete failure events, which is why exec_adj is needed to see drift."""
    p = baseline_params(CFG["baseline"])
    v_full = simulate_pnl(p, CFG, n_trials=60000, seed=1).var()
    v_nojump = simulate_pnl(replace(p, p_e=0.0, tau=0.0), CFG, n_trials=60000, seed=1).var()
    assert (v_full - v_nojump) / v_full > 0.95


def test_exec_adj_registers_volatility():
    """Conditioning on successful execution isolates the continuous price risk,
    so the sigma terms become visible where the unconditional bridges cannot
    see them."""
    p = baseline_params(CFG["baseline"])
    p0 = replace(p, sigma=[0.0] * (p.K1 + p.K2))
    m_on = simulate_metrics(p, CFG, n_trials=60000, seed=1)
    m_off = simulate_metrics(p0, CFG, n_trials=60000, seed=1)
    assert m_on["exec_adj"] - m_off["exec_adj"] > 1e-3


def test_bridges_ordered():
    """Each bridge charges at least as much downside as the paper's literal one."""
    p = baseline_params(CFG["baseline"])
    m = simulate_metrics(p, CFG, n_trials=40000, seed=2)
    assert m["cvar"] >= m["risk_adj"] >= m["expected"]


def test_lambda_elasticity_equals_group_share():
    """The identity the lambda study rests on: because R is linear in each
    weight, dR/dlambda_j is exactly the sum of the terms that weight multiplies,
    so the elasticity of R to lambda_j equals that group's share of R.
    """
    import studies as S
    df = S.lambda_elasticity_summary(CFG)
    assert df["identity_holds"].all()
    weighted = df[df["symbol"] != "-"]
    for _, row in weighted.iterrows():
        assert row["numeric_dR_dlambda"] == pytest.approx(row["analytic_dR_dlambda"], rel=1e-6)


def test_elasticities_partition_R():
    """The three weighted groups plus the unweighted 2*p_e account for all of R."""
    import studies as S
    assert S.lambda_elasticity_summary(CFG)["elasticity_of_R"].sum() == pytest.approx(1.0, abs=1e-12)


def test_R_linear_in_each_lambda():
    """Doubling a weight adds exactly that group's value to R."""
    import studies as S
    from xchain_risk.model import risk as _risk
    p = baseline_params(CFG["baseline"])
    r0 = _risk(p)
    for lam, terms in S.LAMBDA_GROUP.items():
        grp = sum(getattr(r0, t) for t in terms)
        r2 = _risk(replace(p, **{lam: getattr(p, lam) + 1.0}))
        assert r2.R == pytest.approx(r0.R + grp, rel=1e-12)


def test_pin_tracks_model_code_not_head_sha():
    """The pin must survive commits that touch only analysis/.

    Regression: the manifest originally compared HEAD's SHA to the pinned
    commit, so ``commit_matches_pin`` flipped to False the moment the analysis
    tree itself was committed -- reporting drift where none existed.  What the
    study actually needs is that the *model* code is unchanged, so the manifest
    compares the git tree hash of the model package.
    """
    man = manifest(CFG, {}, Path("."))
    assert "commit_matches_pin" not in man, "stale HEAD-SHA comparison is back"
    assert man["model_dir"] == "xchain_risk"
    # In a git checkout the tree hash resolves; outside one it degrades to "".
    if man["model_tree_sha"]:
        assert len(man["model_tree_sha"]) == 40
        assert man["model_unchanged_since_pin"] is True, (
            "model code has drifted from the pinned commit; results may not "
            "correspond to the validated model")


def test_figure_labels_resolve():
    """Every \\ref in the generated LaTeX must have a matching \\label.

    Regression: the subsection referred to both figures in prose only ("the
    regime-dependence figure"), so the two figures were never cross-referenced
    and no float carried a label -- they would have been orphaned in the
    manuscript.  make_figures_tex.py now emits the floats and the TEX markup
    layer emits Fig.~\\ref hooks; this test pins the two sides together.
    """
    import re, tempfile
    import make_subsection, make_figures_tex, make_tables

    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        make_subsection.build(out)
        make_figures_tex.build(out)
        make_tables.build(out)
        body = "".join((out / f).read_text()
                       for f in ("section_vi_d.tex", "figures_xii_xiii.tex",
                                 "tables_iv_vi.tex"))
        md = (out / "section_vi_d.md").read_text()

    refs = set(re.findall(r"\\ref\{(.*?)\}", body))
    labels = set(re.findall(r"\\label\{(.*?)\}", body))
    assert refs, "no cross-references at all -- markup layer regressed"
    assert not (refs - labels), f"dangling refs: {sorted(refs - labels)}"
    # Both figures must actually be referenced, not merely labelled.
    assert {"fig:risk_families", "fig:parameter_sensitivity"} <= refs, (
        "a figure is present but never cross-referenced (orphaned float)")
    # The markdown mirror stays free of LaTeX plumbing.
    assert "\\ref{" not in md and "includegraphics" not in md


def test_markdown_sentence_case():
    """No sentence in the Markdown mirror may start lowercase.

    Regression: the descriptive figure-reference markup is lowercase so it
    reads correctly mid-sentence, but two references land after a full stop,
    which produced "... at 56%. the regime-dependence figure ...".
    """
    import re, tempfile
    import make_subsection

    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        make_subsection.build(out)
        md = (out / "section_vi_d.md").read_text()

    body = "\n".join(l for l in md.splitlines() if not l.startswith(("#", "<!--")))
    bad = re.findall(r"[.!?] +([a-z][a-z-]{2,})", body)
    # Abbreviations that legitimately continue a sentence would appear here;
    # there are none in this text, so any hit is a capitalisation defect.
    assert not bad, f"sentences starting lowercase: {bad}"


def test_integrate_is_additive_to_manuscript(tmp_path):
    """The splice must not touch one float, citation or label of the author's
    text.  Guards the whole point of integrate.py: it edits main.tex so nobody
    hand-edits it, which is only safe if the edit is provably additive."""
    import integrate

    src = tmp_path / "m.tex"
    src.write_text(
        "\\documentclass[journal]{IEEEtran}\n"
        "\\usepackage{graphicx}\n"
        "\\begin{document}\n"
        "\\section{Risk}\\label{section_risk}\n"
        "Text \\cite{a}.\n"
        "\\begin{table}[t!]\\begin{tabular}{|cl|}\\hline\n"
        "$p_e$ & Probability \\\\\n"
        "\\hline\\end{tabular}\\label{table:notations}\\end{table}\n"
        "\\section{Conclusions And Further research}\n"
        "\\end{document}\n", encoding="utf8")
    dst = tmp_path / "out.tex"
    stats = integrate.build(src, dst, TABLES)          # asserts internally

    assert stats["notation_row_added"] is True
    assert set(stats["packages_added"]) == {"booktabs", "threeparttable"}
    out = dst.read_text(encoding="utf8")
    assert out.index("figures_xii_xiii") < out.index("section_vi_d"), \
        "floats must be declared before the prose or they defer past Conclusions"
    assert "\\section{Conclusions" in out
    assert out.index("section_vi_d") < out.index("\\section{Conclusions")


def test_integrate_is_idempotent(tmp_path):
    """Re-running must not double-insert the notation row or the packages."""
    import integrate

    src = tmp_path / "m.tex"
    src.write_text(
        "\\documentclass[journal]{IEEEtran}\n"
        "\\usepackage{graphicx}\n"
        "\\begin{document}\n"
        "\\section{Risk}\\label{section_risk}\n"
        "\\begin{table}[t!]\\begin{tabular}{|cl|}\\hline\n"
        "$p_e$ & Probability \\\\\n"
        "\\hline\\end{tabular}\\label{table:notations}\\end{table}\n"
        "\\section{Conclusions And Further research}\n"
        "\\end{document}\n", encoding="utf8")
    once = tmp_path / "a.tex"
    integrate.build(src, once, TABLES)
    twice = tmp_path / "b.tex"
    stats = integrate.build(once, twice, TABLES)
    assert stats["packages_added"] == []
    assert stats["notation_row_added"] is False
    assert twice.read_text(encoding="utf8").count("$V/D$") == 1
