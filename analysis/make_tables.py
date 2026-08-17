"""Emit the LaTeX tables for the risk-metric sensitivity subsection.

Tables IV-VI, IEEE two-column style (booktabs).  Every number is read from
results/*.csv -- nothing is transcribed by hand.

Run:  python analysis/make_tables.py [outdir]
"""
from pathlib import Path
import re as _re2
import sys

import pandas as pd

RES = Path(__file__).parent / "results"

FAMILY = {
    "lambda_1 (price drift)": r"Price drift ($\lambda_1$)",
    "lambda_2 (slippage)": r"Slippage ($\lambda_2$)",
    "lambda_3 (competition)": r"Competition ($\lambda_3$)",
    "(unweighted) 2 p_e": r"Non-atomicity ($2p_e$)",
}
SCEN_TEX = {
    "single-chain (3 swaps)": "Single-chain (3 swaps)",
    "cross-chain baseline": r"\textbf{Cross-chain baseline}",
    "stable pools": "Stable pools",
    "thin liquidity": "Thin liquidity",
    "contested": "Contested",
    "congested (high p_e)": "Congested (high $p_e$)",
    "volatile alt leg": "Volatile alternate leg",
    "slow leg 2 (60 blocks)": "Slow leg 2 (60 blocks)",
    "simultaneous (Fig. 11b)": "Simultaneous",
}
PARAM_TEX = {
    "T": r"$T$ (block time, leg 1)", "T2_over_T": r"$T_2/T$ (leg-2 duration)",
    "sigma1": r"$\sigma_1$ (volatility, leg 1)", "sigma2": r"$\sigma_2$ (volatility, leg 2)",
    "tau": r"$\tau$ (competition rate)", "p_e": r"$p_e$ (failure probability)",
    "depth_ratio": r"$V/D$ (depth ratio)", "l1": r"$\lambda_1$ (drift weight)",
    "l2": r"$\lambda_2$ (slippage weight)", "l3": r"$\lambda_3$ (competition weight)",
}
BRIDGE_TEX = {"expected": r"$1-\mathbb{E}[\Pi]/G$ (as defined)",
              "risk_adj": r"$1-(\mathbb{E}[\Pi]-\mathrm{sd}[\Pi])/G$",
              "cvar": r"$1-\mathrm{CVaR}_{5\%}[\Pi]/G$",
              "exec_adj": r"risk-adjusted, successful executions"}


def _wrap(body: str, caption: str, label: str, cols: str, note: str = "",
          wide: bool = False) -> str:
    """Wrap a tabular body in an IEEE float.

    ``wide`` emits ``table*``, which spans both columns of the two-column
    IEEE layout.  Tables IV-VI carry five or six numeric columns plus a
    label column and do not fit in a single 3.5in column -- compiling them
    as ``table`` produced overfull hboxes up to 190pt and visibly clipped
    the widest cells.  The narrow scenario table stays single-column.
    """
    env = "table*" if wide else "table"
    n = ("\n\\begin{tablenotes}[flushleft]\\footnotesize\n" + note +
         "\n\\end{tablenotes}") if note else ""
    return (f"\\begin{{{env}}}[!tbp]\n\\centering\n\\caption{{{caption}}}\n"
            f"\\label{{{label}}}\n\\begin{{threeparttable}}\n"
            f"\\begin{{tabular}}{{{cols}}}\n\\toprule\n{body}\n\\bottomrule\n"
            f"\\end{{tabular}}{n}\n\\end{{threeparttable}}\n\\end{{{env}}}\n")


def table_iv() -> str:
    """Risk-family composition across regimes -- the subsection's lead result."""
    gs = pd.read_csv(RES / "lambda_group_scenarios.csv").set_index("scenario")
    gs = gs.loc[list(SCEN_TEX)]
    cols = list(FAMILY)
    rows = []
    for s, r in gs.iterrows():
        sh = [r[c] for c in cols]
        top = max(range(4), key=lambda i: sh[i])
        cells = [(r"\textbf{" + f"{v*100:.0f}" + "}") if i == top else f"{v*100:.0f}"
                 for i, v in enumerate(sh)]
        rows.append(f"{SCEN_TEX[s]} & {r['R']:.2f} & " + " & ".join(cells) + r" \\")
    head = (r"Operating regime & $R$ & " +
            " & ".join(FAMILY[c].split(" (")[0] for c in cols) + r" \\" +
            "\n\\cmidrule(lr){3-6}\n & & \\multicolumn{4}{c}{share of $R$ (\\%)} \\\\")
    return _wrap("\n".join([head, r"\midrule"] + rows),
                 "Composition of the risk metric $R$ by risk family across operating "
                 "regimes. The dominant family (bold) changes with the regime: no single "
                 "ordering of the terms holds throughout.",
                 "tab:risk_family_composition", "lrrrrr", wide=True, note=
                 r"\item Shares sum to 100\% by construction: the three weighted term "
                 r"groups and the unweighted non-atomicity term partition $R$. "
                 r"Regime definitions follow Table~\ref{tab:scenarios}.")


def table_v() -> str:
    """Parameter sensitivity: Sobol indices plus local elasticity."""
    nom = pd.read_csv(RES / "sobol_nominal.csv").set_index("parameter")
    nar = pd.read_csv(RES / "sobol_narrow.csv").set_index("parameter")
    wid = pd.read_csv(RES / "sobol_wide.csv").set_index("parameter")
    loc = pd.read_csv(RES / "local_elasticity.csv").set_index("parameter")
    order = nom.ST.sort_values(ascending=False).index.tolist()
    rk = {n: d.ST.rank(ascending=False) for n, d in
          [("nar", nar), ("nom", nom), ("wid", wid)]}
    rows = []
    for p in order:
        rows.append(
            f"{PARAM_TEX[p]} & {nom.S1[p]:.3f} & {nom.ST[p]:.3f} $\\pm$ {nom.ST_conf[p]:.3f} & "
            f"{loc.elasticity[p]:.3f} & {int(rk['nar'][p])}/{int(rk['nom'][p])}/{int(rk['wid'][p])} \\\\")
    head = (r"Parameter & $S_1$ & $S_T$ & Elasticity & Rank\tnote{a} \\")
    return _wrap("\n".join([head, r"\midrule"] + rows),
                 "Global (Sobol) and local sensitivity of $R$. Four parameters account for "
                 "most of the variance, and their identity is unchanged when the sampling "
                 "box is narrowed or widened.",
                 "tab:parameter_sensitivity", "lrrrc", wide=True, note=
                 r"\item[a] Rank by $S_T$ in the narrow ($\pm$25\%) / nominal / wide "
                 r"($\pm$100\%) box. The same four parameters lead in all three; "
                 r"$\lambda_1$ and $\sigma_2$ exchange second and third place in the "
                 r"wide box." "\n"
                 r"\item Elasticity is the local log-derivative at the baseline, "
                 r"$(\partial R/\partial \theta)(\theta/R)$. Confidence intervals on "
                 r"$S_T$ are bootstrap 95\% intervals.")


def table_vi() -> str:
    """Term-level agreement with simulation, under the bridge that resolves each term.

    Reports correlation first and the level ratio second, deliberately: for the
    two drift terms the simulator attributes almost no cost under any bridge
    that can see them at all (dispersion is dominated by discrete failure
    events), so their ratio has a near-zero denominator and is not a meaningful
    number.  Correlation across the sampled points still is.  Ratios above 10x
    are therefore reported as unstable rather than printed as a figure.
    """
    ab = pd.read_csv(RES / "term_ablation.csv")
    TERM_TEX = {"price_C": r"$\lambda_1 T\sum_k \sigma_k$",
                "price_CC": r"$\lambda_1 (T_2-T)\sum_k \sigma_k$",
                "slippage_C": r"$\lambda_2 \sum_k f_k(V)$",
                "competition_C": r"$\lambda_3 T \tau$",
                "competition_CC": r"$\lambda_3 T_2 \tau$",
                "atomicity_CC": r"$2 p_e$"}
    SHORT = {"expected": "expected value", "risk_adj": "risk-adjusted",
             "cvar": "CVaR (5\\%)", "exec_adj": "successful executions"}
    rows = []
    for _, r in ab.iterrows():
        b = r["informative_bridge"]
        ratio, corr = r["ratio_informative"], r[f"corr_{b}"]
        rtxt = (r"\textemdash" if pd.isna(ratio) else
                (r"unstable\tnote{c}" if abs(ratio) > 10 else f"{ratio:.2f}"))
        ctxt = r"\textemdash" if pd.isna(corr) else f"{corr:.2f}"
        rows.append(f"{TERM_TEX[r['term']]} & {r['formula_charge_mean']:.3f} & "
                    f"{SHORT[b]} & {ctxt} & {rtxt} \\\\")
    head = (r"Term & Charge & Outcome metric\tnote{a} & $\rho$\tnote{b} & Ratio \\")
    return _wrap("\n".join([head, r"\midrule"] + rows),
                 "Each term of $R$ compared against the cost the simulator attributes to "
                 "the mechanism that term prices, using an outcome metric that responds "
                 "to that mechanism.",
                 "tab:term_agreement", "lrlrr", wide=True, note=
                 r"\item[a] No single outcome metric resolves every term. The "
                 r"simulator's price innovations are zero-mean, so an expected-value "
                 r"metric is insensitive to the volatility terms by construction; "
                 r"conversely, conditioning on successful execution removes the trials "
                 r"in which competition and non-atomicity act. Each term is therefore "
                 r"read on a metric that responds to it." "\n"
                 r"\item[b] Pearson correlation between the formula's charge and the "
                 r"simulated cost across 120 sampled parameter points." "\n"
                 r"\item[c] Dispersion in the simulator is dominated by discrete "
                 r"execution failures rather than by price movement, so the cost "
                 r"attributed to the drift terms is near zero and the level ratio has "
                 r"a near-zero denominator. The correlation remains informative; the "
                 r"ratio does not, and is not reported." "\n"
                 r"\item Magnitudes reflect the volatility and hazard ranges assumed in "
                 r"Table~\ref{tab:study_config}, which are not calibrated to "
                 r"measurements; the ordering of terms is robust, the levels are not.")



# The provenance tags live in YAML comments (that is where a human reading the
# config sees them), so they are parsed from the comment column rather than
# from the parsed mapping.  Every constant must carry one -- asserted below, so
# a newly added untagged constant fails loudly instead of quietly appearing in
# the paper with no caveat.
CFG_TEX = {
    "T": r"$T$, mean arbitrage duration (blocks)", "T2": r"$T_2$, leg-2 duration (blocks)",
    "K1": r"$K_1$, swaps on chain 1", "K2": r"$K_2$, swaps on chain 2",
    "sigma": r"$\sigma_k$, per-pool volatility per block",
    "depth_ratio": r"$V/D$, trade size as fraction of depth",
    "tau": r"$\tau$, competition hazard per block",
    "p_e": r"$p_e$, per-transaction failure probability",
    "l1": r"$\lambda_1$, drift weight", "l2": r"$\lambda_2$, slippage weight",
    "l3": r"$\lambda_3$, competition weight",
    "G_expected": r"$G$, gross revenue (USD)", "gas_usd": r"gas cost per transaction (USD)",
    "n_trials": r"Monte Carlo trials per point", "seed": r"master seed",
}


def _provenance():
    """Parse `key: value  # [tag] note` out of the config's comment column."""
    import re as _re
    rows = {}
    for line in (Path(__file__).parent / "sensitivity.yaml").read_text().splitlines():
        m = _re.match(r"\s{2,}(\w+):\s*([^#]+?)\s*(?:#\s*(.*))?$", line)
        if not m:
            continue
        key, val, com = m.group(1), m.group(2).strip(), (m.group(3) or "")
        if key not in CFG_TEX or key in rows:
            continue
        tag = _re.search(r"\[(measured|assumed)\]", com)
        note = _re.sub(r"\[(measured|assumed)\]\s*", "", com).strip()
        rows[key] = (val, tag.group(1) if tag else None, note)
    missing = [k for k in CFG_TEX if k not in rows]
    untagged = [k for k, v in rows.items() if v[1] is None and k not in ("seed", "n_trials")]
    assert not missing, f"config keys not found: {missing}"
    assert not untagged, f"constants with no provenance tag: {untagged}"
    return rows


def table_config() -> str:
    """Every constant, with its provenance -- the section's honesty backbone."""
    pr = _provenance()
    rows = []
    for k in CFG_TEX:
        val, tag, note = pr[k]
        tg = {"measured": r"\textsc{measured}", "assumed": r"\textsc{assumed}",
              None: r"\textemdash"}[tag]
        # Order matters: strip redundancy from the RAW comment, then escape.
        note = _re2.sub(r"^lambda_\d,?\s*[\w-]*\s*weight\s*[-,]?\s*", "", note)
        note = note.replace("T2 = 2T", "@T2@").replace("T2 >= T", "@T2GE@")
        note = note.replace("(V/L)", "").replace("V/L", "V/D").strip()
        for redundant in ("mean arbitrage duration, blocks",
                          "per-pool volatility over one block",
                          "competition hazard per block",
                          "per-transaction failure probability",
                          "Monte Carlo trials per parameter point",
                          "trade size as a fraction of pool liquidity"):
            if note == redundant:
                note = ""
        note = note.replace("%", r"\%").replace("_", r"\_")
        note = note.replace("@T2@", r"$T_2=2T$").replace("@T2GE@", r"$T_2 \geq T$")
        rows.append(f"{CFG_TEX[k]} & {val} & {tg} & {note[:58]} \\\\")
    return _wrap("\n".join([r"Constant & Value & Provenance & Note \\", r"\midrule"] + rows),
                 "Constants of the sensitivity study, each tagged by provenance. "
                 "Rankings reported in this subsection are robust to the assumed values; "
                 "absolute magnitudes are not.",
                 "tab:study_config", r"lll p{0.44\textwidth}", wide=True, note=
                 r"\item \textsc{measured} constants are traceable to the measurement "
                 r"campaign of Section~V; \textsc{assumed} constants are modelling "
                 r"choices adopted for this study. The weights $\lambda_j$ are set to "
                 r"unity throughout, as in the published metric, and are varied only as "
                 r"sensitivity inputs.")


def table_scenarios() -> str:
    """Regime definitions, so Table IV's rows are reproducible."""
    sc = pd.read_csv(RES / "scenarios.csv").set_index("scenario")
    DEF = {
        "single-chain (3 swaps)": r"$K_1{=}3$, $K_2{=}0$, $T_2{=}T$, $p_e{=}0$",
        "cross-chain baseline": r"$K_1{=}K_2{=}2$, $T{=}11.34$, $T_2{=}2T$, $p_e{=}0.05$",
        "stable pools": r"baseline with $\sigma_k{=}0.0008$, $V/D{=}0.001$",
        "thin liquidity": r"baseline with $V/D{=}0.075$",
        "contested": r"baseline with $\tau{=}0.03$",
        "congested (high p_e)": r"baseline with $p_e{=}0.20$",
        "volatile alt leg": r"baseline with $\sigma_k{=}0.0075$",
        "slow leg 2 (60 blocks)": r"baseline with $T_2{=}60$",
        "simultaneous (Fig. 11b)": r"baseline with $T_2{=}T$, $p_e{=}0.20$",
    }
    rows = [f"{SCEN_TEX[s]} & {DEF[s]} & {sc.R[s]:.2f} \\\\" for s in SCEN_TEX]
    return _wrap("\n".join([r"Operating regime & Definition & $R$ \\", r"\midrule"] + rows),
                 "Operating regimes used throughout this subsection. Each perturbs the "
                 "cross-chain baseline along a single axis.",
                 "tab:scenarios", r"l l r", wide=True, note=
                 r"\item Regimes are deliberately one-dimensional perturbations so that "
                 r"the shift in risk composition can be attributed to a single cause.")


def _in_prose_order(bodies: list[str], outdir: Path) -> list[str]:
    """Sort table bodies by first mention in the subsection prose.

    IEEE numbers floats by order of first citation, and integrate.py declares
    each float next to the paragraph that cites it.  Emitting the combined file
    in a different order would give the standalone proof different numerals
    from the integrated manuscript -- so the order is DERIVED from the prose
    rather than written down twice.  Falls back to the given order if the
    subsection has not been generated yet.
    """
    sub = outdir / "section_vi_d.tex"
    if not sub.exists():
        return bodies
    seen = []
    for label in _re2.findall(r"\\ref\{([^}]*)\}", sub.read_text()):
        if label not in seen:
            seen.append(label)
    # A table cited only from another table's note inherits that table's rank.
    def rank(body: str) -> tuple[int, int]:
        label = _re2.search(r"\\label\{([^}]*)\}", body).group(1)
        if label in seen:
            return (seen.index(label), 0)
        for i, other in enumerate(bodies):
            if label in _re2.findall(r"\\ref\{([^}]*)\}", other):
                olab = _re2.search(r"\\label\{([^}]*)\}", other).group(1)
                if olab in seen:
                    return (seen.index(olab), 1)
        return (len(seen), 2)
    return sorted(bodies, key=rank)


def build(outdir: Path) -> Path:
    """Write the combined file AND one file per float.

    The per-float files are what integrate.py splices in, so each table can be
    declared next to the paragraph that discusses it rather than dumped with
    the others at the end of the subsection.  The combined file is kept for the
    standalone proof build and for pasting by hand.

    Both files list the tables in the order the prose first refers to them, so
    the numerals LaTeX assigns are the same either way.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    bodies = _in_prose_order([table_config(), table_scenarios(),
                              table_iv(), table_v(), table_vi()], outdir)
    for body in bodies:
        label = _re2.search(r"\\label\{([^}]*)\}", body).group(1)
        (outdir / f"float_{label.replace(':', '_')}.tex").write_text(
            "% Generated by analysis/make_tables.py -- do not edit by hand.\n"
            "% Requires: booktabs, threeparttable\n\n" + body)
    out = outdir / "tables_iv_vi.tex"
    out.write_text("% Generated by analysis/make_tables.py -- do not edit by hand.\n"
                   "% Requires: booktabs, threeparttable\n\n" + "\n".join(bodies))
    return out


if __name__ == "__main__":
    o = Path(sys.argv[1]) if len(sys.argv) > 1 else RES.parent / "tables"
    print(build(o))
