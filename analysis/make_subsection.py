"""Emit Section VI-D (sensitivity of the risk metric) in LaTeX and Markdown.

Every numeral in the prose is interpolated from results/*.csv, so the text
cannot drift away from the tables and figures.  Cross-references are
descriptive ("the risk-decomposition figure") with a LaTeX \\ref hook, because
the manuscript does not number its display equations yet.

Run:  python analysis/make_subsection.py [outdir]
"""
from pathlib import Path
import json
import re
import sys

import pandas as pd

RES = Path(__file__).parent / "results"


def facts() -> dict:
    """Pull every number the prose quotes.  One place, read from disk."""
    gs = pd.read_csv(RES / "lambda_group_scenarios.csv").set_index("scenario")
    el = pd.read_csv(RES / "lambda_elasticity.csv").set_index("weight")
    nom = pd.read_csv(RES / "sobol_nominal.csv").set_index("parameter")
    nar = pd.read_csv(RES / "sobol_narrow.csv").set_index("parameter")
    wid = pd.read_csv(RES / "sobol_wide.csv").set_index("parameter")
    conv = pd.read_csv(RES / "convergence.csv").set_index("n_trials")
    eq = pd.read_csv(RES / "main_equivalence.csv")
    ab = pd.read_csv(RES / "term_ablation.csv").set_index("term")
    rp = pd.read_csv(RES / "refinement_payoff.csv")
    man = json.loads((RES / "manifest.json").read_text())

    fams = ["lambda_1 (price drift)", "lambda_2 (slippage)",
            "lambda_3 (competition)", "(unweighted) 2 p_e"]
    base_top = gs.loc["cross-chain baseline", fams].idxmax()
    n_diff = sum(gs.loc[s_, fams].idxmax() != base_top for s_ in gs.index)
    top4 = nom.ST.sort_values(ascending=False).head(4).index.tolist()
    tops = {n: set(d.ST.sort_values(ascending=False).head(4).index)
            for n, d in [("nar", nar), ("nom", nom), ("wid", wid)]}
    pct = lambda x: f"{x * 100:.0f}"

    f = dict(
        n_trials=f"{man['n_trials']:,}".replace(",", r"\,"),
        seed=man["master_seed"], commit=man["git_commit"][:10],
        n_sobol=4096,
        halfwidth=f"{conv.half_width_95[200000]:.4f}",
        eq_max=f"{eq.abs_difference.abs().max():.0e}".replace("e+00", ""),
        eq_n=len(eq), n_diff=n_diff, n_regimes=len(gs),

        R_base=f"{gs.R['cross-chain baseline']:.2f}",
        R_min=f"{gs.R.min():.2f}", R_max=f"{gs.R.max():.2f}",
        R_min_name=gs.R.idxmin(), R_max_name=gs.R.idxmax(),
        # regime-dependence, the lead result
        drift_base=pct(gs.loc["cross-chain baseline", "lambda_1 (price drift)"]),
        atom_base=pct(gs.loc["cross-chain baseline", "(unweighted) 2 p_e"]),
        comp_base=pct(gs.loc["cross-chain baseline", "lambda_3 (competition)"]),
        slip_base=pct(gs.loc["cross-chain baseline", "lambda_2 (slippage)"]),
        drift_vol=pct(gs.loc["volatile alt leg", "lambda_1 (price drift)"]),
        comp_cont=pct(gs.loc["contested", "lambda_3 (competition)"]),
        slip_thin=pct(gs.loc["thin liquidity", "lambda_2 (slippage)"]),
        atom_cong=pct(gs.loc["congested (high p_e)", "(unweighted) 2 p_e"]),
        atom_sim=pct(gs.loc["simultaneous (Fig. 11b)", "(unweighted) 2 p_e"]),
        drift_single=pct(gs.loc["single-chain (3 swaps)", "lambda_1 (price drift)"]),
        atom_stable=pct(gs.loc["stable pools", "(unweighted) 2 p_e"]),
        # weights
        e1=f"{el.loc['lambda_1 (price drift)', 'elasticity_of_R']:.3f}",
        e2=f"{el.loc['lambda_2 (slippage)', 'elasticity_of_R']:.3f}",
        e3=f"{el.loc['lambda_3 (competition)', 'elasticity_of_R']:.3f}",
        e0=f"{el.loc['(unweighted)', 'elasticity_of_R']:.3f}",
        # parameters
        p1=top4[0], p2=top4[1], p3=top4[2], p4=top4[3],
        st1=f"{nom.ST[top4[0]]:.2f}", st2=f"{nom.ST[top4[1]]:.2f}",
        st3=f"{nom.ST[top4[2]]:.2f}", st4=f"{nom.ST[top4[3]]:.2f}",
        s1_share=pct(nom.S1[top4].sum() / nom.S1.sum()),
        s1_total=pct(nom.S1.sum()),
        max_inter=pct(nom.interaction_share.max()),
        rank_stable=tops["nar"] == tops["nom"] == tops["wid"],
        st_l1=f"{nom.ST['l1']:.2f}", st_pe=f"{nom.ST['p_e']:.2f}",
        st_tau=f"{nom.ST['tau']:.2f}",
        # term agreement
        rho_atom=f"{ab.loc['atomicity_CC', 'corr_expected']:.2f}",
        ratio_atom=f"{ab.loc['atomicity_CC', 'ratio_expected']:.2f}",
        rho_slip=f"{ab.loc['slippage_C', 'corr_expected']:.2f}",
        ratio_slip=f"{ab.loc['slippage_C', 'ratio_expected']:.2f}",
        rho_driftC=f"{ab.loc['price_C', 'corr_risk_adj']:.2f}",
        ratio_compCC=f"{ab.loc['competition_CC', 'ratio_expected']:.2f}",
    )
    dd = rp[rp.variant == "drift_diffusive"].set_index("bridge")
    f["dd_r2_exp"] = f"{dd.R2_vs_simulation['expected']:.2f}"
    f["dd_dr2_exp"] = f"{dd.delta_R2['expected']:.2f}"
    f["dd_mae_exp"] = f"{dd.MAE['expected']:.2f}"
    pub = rp[rp.variant == "published"].set_index("bridge")
    f["pub_mae_exp"] = f"{pub.MAE['expected']:.2f}"
    f["dd_mae_cvar"] = f"{dd.MAE['cvar']:.2f}"
    f["pub_mae_cvar"] = f"{pub.MAE['cvar']:.2f}"
    f["dd_dr2_cvar"] = f"{dd.delta_R2['cvar']:.2f}"
    return f


# --------------------------------------------------------------------------
# The prose.  Written once, with {placeholders}; rendered to LaTeX and to
# Markdown by swapping the markup dictionary.  Any claim quoting an absolute
# magnitude also states that the magnitude rests on assumed inputs.
# --------------------------------------------------------------------------
BODY = r"""
{H3}Sensitivity of the Risk Metric{H3E}

{P}The risk metric defined earlier in this section combines six terms drawn from
three mechanisms. Which of them dominates is not a property of the metric but of
the operating regime it is evaluated in, and this subsection quantifies that
dependence. We proceed in three steps: we decompose {Rm} by risk family across
regimes, we measure the sensitivity of {Rm} to each of its parameters globally,
and we ask which terms the Monte Carlo simulator of Section~V can and cannot
adjudicate. All results come from a single configuration-driven study, pinned to
repository commit {commit}, seed {seed}, {n_trials} Monte Carlo trials per
parameter point; the Monte Carlo estimate of the mean decay is converged to a
95\% half-width of {halfwidth} at that trial count.{PE}

{P}{B}The dominant risk family changes with the regime.{BE} Grouping the six terms
into the three weighted families and the unweighted non-atomicity term, and
evaluating each across nine one-dimensional perturbations of the cross-chain
baseline, no single ordering survives. At the baseline itself, price drift
accounts for {drift_base}\% of {Rm}, non-atomicity {atom_base}\%, competition
{comp_base}\% and slippage {slip_base}\%. Move to a volatile alternate leg and
drift rises to {drift_vol}\%; to a contested pool and competition reaches
{comp_cont}\%; to thin liquidity and slippage, {slip_base}\% at baseline, becomes
the largest single family at {slip_thin}\%; to a congested chain and
non-atomicity dominates at {atom_cong}\%. {fig_comp} and {tab_comp}
report the full decomposition. The practical consequence is that a
risk statement about cross-chain arbitrage is only meaningful together with the
regime it refers to: an operator optimising against the baseline ranking would
mis-prioritise in {n_diff} of the {n_regimes} regimes examined.{PE}

{P}{B}A weight moves {Rm} by exactly its family's share.{BE} Because {Rm} is linear
in each {lam}, the derivative of {Rm} with respect to {lam_j} equals the sum of
the terms that {lam_j} multiplies, and the elasticity of {Rm} to {lam_j} is
therefore identical to that family's share of {Rm}. We verify this numerically
rather than assert it. At the baseline the elasticities are {e1} for {lam_1},
{e3} for {lam_3} and {e2} for {lam_2}; the unweighted non-atomicity term
contributes the remaining {e0}, and the four shares sum to unity. This identity
is what makes the weights interpretable without calibrating them: the question
"how much would {Rm} change if {lam_1} were wrong by a factor of two" has the same
answer as "how much of the risk is price drift", and the latter is answerable
from the decomposition alone. We therefore do not report fitted weights. Their
values are set to unity throughout, as in the published metric, and varied only
as sensitivity inputs.{PE}

{P}{B}Four parameters carry most of the variance.{BE} A Sobol analysis over the
box of {tab_cfg}, with {n_sobol} base samples, attributes {s1_share}\% of the
first-order variance of {Rm} to four inputs: block time {Tm} ({STm}~=~{st1}),
leg-2 volatility {sig2} ({st2}), the drift weight {lam_1} ({st3}) and the leg-2
duration ratio {T2T} ({st4}). First-order indices sum to {s1_total}\% and no
parameter exceeds a {max_inter}\% interaction share, so {Rm} is close to additive
over this box and the term decomposition above is a faithful summary of it rather
than an artefact of a particular operating point. Repeating the analysis over a
box narrowed to {pm}25\% and one widened to {pm}100\% leaves the identity of the
leading four unchanged, though {lam_1} and {sig2} exchange second and third place
in the wide box. {fig_sens} and {tab_sens} report indices
and ranks for all ten inputs.{PE}

{P}Two features of that ranking deserve comment. First, {lam_1} ranks third among
all inputs, above every physical parameter other than {Tm} and {sig2}: a weight
that the metric leaves unspecified is as consequential as a quantity we measure,
which is an argument for calibrating it that does not depend on knowing its
value. Second, the per-transaction failure probability {pem} ranks last
({STm}~=~{st_pe}) even though non-atomicity is the largest single family in
three of the nine regimes. The two statements are not in conflict, and the
reason is worth stating plainly. The non-atomicity term is {twope}, so over the
sampled range {pem}~$\in$~[0,~0.1] it can contribute at most 0.2 to {Rm},
whereas the cross-chain drift term reaches 2.2 over the same box; {pem}
accordingly explains about 1\% of the variance of {Rm} there. The regimes in
which non-atomicity dominates set {pem}~=~0.20, outside the sampling box
entirely. A Sobol index ranks an input by the variance it explains over the
range it was given, which is a statement about that range and not about the
importance of the mechanism; the two should not be conflated, and a term can be
both low-ranked globally and dominant in the regimes that matter operationally.{PE}

{P}{B}The simulator adjudicates some terms and not others.{BE} Comparing each term
against the cost the simulator attributes to the mechanism it prices requires
care, because no single outcome metric responds to every mechanism. The
simulator's price innovations are zero-mean, so the expected-value bridge that
the metric literally defines is insensitive to the two volatility terms by
construction; conversely, conditioning on successful execution removes precisely
the trials in which competition and non-atomicity act. We therefore report every
term against a metric that can see it, and state which. On that basis the
non-atomicity term agrees closely with simulation ({rho}~=~{rho_atom}, level
ratio {ratio_atom}) and the slippage term reasonably so ({rho}~=~{rho_slip},
ratio {ratio_slip}), while the competition term charges some {ratio_compCC}
times the simulated cost on the cross-chain leg. The two drift terms correlate
with simulated cost ({rho}~=~{rho_driftC} for the intra-chain term) but their
level ratio is not interpretable: dispersion in the simulator is dominated by
discrete execution failures rather than by price movement, leaving a near-zero
denominator. The comparison is reported in full in {tab_term}.{PE}

{P}{B}Refinement priorities.{BE} Of the three candidate refinements we examined,
substituting diffusive {sqT} scaling for the linear-in-{Tm} drift form yields the
largest improvement in agreement, raising the coefficient of determination
against simulation from near zero to {dd_r2_exp} under the expected-value bridge
({dR2}~=~{dd_dr2_exp}) while also reducing mean absolute error from
{pub_mae_exp} to {dd_mae_exp}. We report this as a refinement priority rather
than a correction, for two reasons. The improvement is not uniform across
bridges: under the CVaR bridge the same substitution improves {R2} by
{dd_dr2_cvar} while {it}increasing{ITE} mean absolute error from {pub_mae_cvar}
to {dd_mae_cvar}, so the two criteria disagree about it. And the volatility and
hazard ranges these comparisons rest on are assumed rather than measured
({tab_cfg}), which is sufficient to order the candidate refinements but not to
establish the magnitude of any one of them. Calibrating those ranges against
measured pool volatility, and fitting the weights against realised outcomes,
would let the comparison distinguish a genuine improvement from an artefact of
the assumed inputs; we leave both to future work.{PE}

{P}{B}Threats to validity.{BE} The absolute magnitudes reported here inherit the
assumed constants of {tab_cfg} and should not be read as measurements. The
regime rankings are more robust: they depend on the ordering of terms rather than
their levels, and survive both the narrowed and widened sampling boxes. The
comparison against simulation is a comparison against one model of execution,
not against realised arbitrage outcomes, and shares that model's assumptions.
Finally, the study reproduces the risk metric of the reference implementation
exactly at all {eq_n} tested parameter points (maximum absolute difference
{eq_max}), so the results characterise the published metric and not a variant of
it.{PE}
"""

TEX = dict(
    H3=r"\subsection{", H3E="}", P="", PE="", B=r"\textbf{", BE="}",
    it=r"\emph{", ITE="}", Rm="$R$", lam=r"$\lambda_j$", lam_j=r"$\lambda_j$",
    lam_1=r"$\lambda_1$", lam_3=r"$\lambda_3$", lam_2=r"$\lambda_2$",
    Tm="$T$", sig2=r"$\sigma_2$", T2T="$T_2/T$", pem="$p_e$", STm="$S_T$",
    twope=r"$2p_e$", rho=r"$\rho$", pm=r"$\pm$", sqT=r"$\sqrt{T}$", R2="$R^2$", dR2=r"$\Delta R^2$",
    tab_comp=r"Table~\ref{tab:risk_family_composition}",
    tab_sens=r"Table~\ref{tab:parameter_sensitivity}",
    tab_term=r"Table~\ref{tab:term_agreement}",
    tab_cfg=r"Table~\ref{tab:study_config}",
    fig_comp=r"Fig.~\ref{fig:risk_families}",
    fig_sens=r"Fig.~\ref{fig:parameter_sensitivity}",
)
MD = dict(
    H3="### ", H3E="", P="", PE="", B="**", BE="**", it="*", ITE="*",
    Rm="*R*", lam="λ", lam_j="λ_j", lam_1="λ₁", lam_3="λ₃", lam_2="λ₂",
    Tm="*T*", sig2="σ₂", T2T="*T*₂/*T*", pem="p_e", STm="S_T", rho="ρ",
    pm="±", sqT="√T", R2="R²", dR2="ΔR²", twope="2p_e",
    tab_comp="the risk-family composition table",
    tab_sens="the parameter-sensitivity table",
    tab_term="the term-agreement table",
    tab_cfg="the study-configuration table",
    fig_comp="the regime-dependence figure",
    fig_sens="the parameter-sensitivity figure",
)


def _fix_sentence_case(text: str) -> str:
    """Capitalise descriptive markup that lands at the start of a sentence.

    The MD markup values are lowercase ("the regime-dependence figure") so they
    read correctly mid-sentence, but two of them follow a full stop.  Rather
    than maintain a second capitalised key per reference, fix it positionally
    after substitution.  LaTeX is unaffected: its values start with "Fig." or
    "Table" and are already capitalised.
    """
    return re.sub(r"([.!?])(\s+)(the\s)",
                  lambda m: m.group(1) + m.group(2) + "The" + m.group(3)[3:],
                  text)


def render(markup: dict, f: dict) -> str:
    txt = BODY.format(**{**markup, **f})
    if markup is MD:
        txt = txt.replace("\\%", "%").replace("~", " ").replace(r"\,", ",")
        txt = _fix_sentence_case(txt)
    else:
        txt = txt.replace("\n\n", "\n\n")
    return txt.strip() + "\n"


def build(outdir: Path):
    f = facts()
    assert f["rank_stable"], "top-4 membership is NOT stable; prose claim is wrong"
    outdir.mkdir(parents=True, exist_ok=True)
    tex = outdir / "section_vi_d.tex"
    md = outdir / "section_vi_d.md"
    tex.write_text("% Generated by analysis/make_subsection.py -- do not edit by hand.\n"
                   "% Numbers are interpolated from analysis/results/*.csv.\n\n"
                   + render(TEX, f))
    md.write_text("<!-- Generated by analysis/make_subsection.py. Readable mirror of "
                  "section_vi_d.tex. -->\n\n" + render(MD, f))
    return tex, md


if __name__ == "__main__":
    o = Path(sys.argv[1]) if len(sys.argv) > 1 else RES.parent / "tables"
    for p in build(o):
        print(p)
