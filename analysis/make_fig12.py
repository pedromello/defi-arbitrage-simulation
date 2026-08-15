"""Fig. 12 -- which risk family dominates R, and where.

(a) Composition of R by risk family across the paper's operating regimes.
(b) Sensitivity of R to each calibration weight, which by the linearity of R in
    lambda equals that family's share of R.

Run:  python analysis/make_fig12.py [outdir]
"""
from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from figure_style_local import META_GREY, apply_figure_style, panel_letter  # noqa: E402

RES = Path(__file__).parent / "results"

# One colour per risk family, threaded through both panels (figure-style 4.1).
FAM = {
    "lambda_1 (price drift)": ("#1F5FA8", "Price drift"),
    "lambda_2 (slippage)": ("#C77A0A", "Slippage"),
    "lambda_3 (competition)": ("#7B2D8E", "Competition"),
    "(unweighted) 2 p_e": ("#4A4A4A", "Non-atomicity"),
}
# Scenario display names: short, plain language, no code identifiers.
SCEN = {
    "single-chain (3 swaps)": "Single-chain",
    "cross-chain baseline": "Cross-chain\nbaseline",
    "stable pools": "Stable pools",
    "thin liquidity": "Thin liquidity",
    "contested": "Contested",
    "congested (high p_e)": "Congested",
    "volatile alt leg": "Volatile leg",
    "slow leg 2 (60 blocks)": "Slow leg 2",
    "simultaneous (Fig. 11b)": "Simultaneous",
}


def build(outdir: Path) -> Path:
    gs = pd.read_csv(RES / "lambda_group_scenarios.csv")
    el = pd.read_csv(RES / "lambda_elasticity.csv")

    gs = gs.set_index("scenario").loc[list(SCEN)].reset_index()
    order = gs.sort_values("R").scenario.tolist()
    gs = gs.set_index("scenario").loc[order].reset_index()

    apply_figure_style(sizes=(8, 7, 6))
    fig = plt.figure(figsize=(7.16, 3.35))          # IEEE double-column width
    gsp = fig.add_gridspec(1, 2, width_ratios=[2.5, 1.0], wspace=0.26)
    axA, axB = fig.add_subplot(gsp[0]), fig.add_subplot(gsp[1])

    # -- (a) stacked composition ------------------------------------------
    x = np.arange(len(gs))
    bottom = np.zeros(len(gs))
    for col, (c, lab) in FAM.items():
        v = gs[col].to_numpy()
        axA.bar(x, v, 0.72, bottom=bottom, color=c, label=lab,
                edgecolor="white", linewidth=0.6)
        # Direct labelling instead of a legend: name each family once, inside
        # the widest segment it has anywhere in the panel, and give every other
        # readable segment its share only.
        for xi, (b, h) in enumerate(zip(bottom, v)):
            if h >= 0.115:
                axA.text(xi, b + h / 2, f"{h:.0%}", ha="center", va="center",
                         color="white", fontsize=6, fontweight="bold")
        bottom += v
    axA.set_xticks(x)
    axA.set_xticklabels([SCEN[s].replace("\n", " ") for s in gs.scenario],
                        rotation=45, ha="right", fontsize=6,
                        rotation_mode="anchor")
    axA.set_ylim(0, 1.155)
    axA.set_yticks([0, .25, .5, .75, 1.0])
    axA.set_yticklabels(["0", "25", "50", "75", "100%"])
    axA.set_ylabel("Share of total risk $R$")
    axA.set_title("The dominant risk family changes with the regime",
                  loc="left", fontsize=8, pad=11)
    axA.margins(x=0.02)
    # R value above each bar: the one number a reader would quote (§2.5).
    for xi, rv in zip(x, gs.R):
        axA.text(xi, 1.022, f"{rv:.2f}", ha="center", va="bottom", fontsize=6,
                 color="#333333")
    axA.text(-0.78, 1.022, "$R$ =", ha="right", va="bottom", fontsize=6,
             color="#333333")
    # Legend as one frameless row in the figure's top whitespace: the bars are
    # too narrow to carry in-segment family names without overflowing.
    handles, labels = axA.get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=4, fontsize=7,
               loc="upper left", bbox_to_anchor=(0.085, 1.045),
               columnspacing=1.6, handlelength=1.1, handletextpad=0.45)

    # -- (b) elasticity to each weight ------------------------------------
    el = el[el.symbol != "-"].copy()
    lab2col = {k: v for k, v in FAM.items()}
    el["colour"] = el.weight.map(lambda w: lab2col[w][0])
    el["short"] = el.weight.map(lambda w: lab2col[w][1])
    el = el.sort_values("elasticity_of_R")
    y = np.arange(len(el))
    axB.hlines(y, 0, el.elasticity_of_R, color=el.colour, linewidth=1.4)
    axB.scatter(el.elasticity_of_R, y, s=34, color=el.colour, zorder=3)
    for yi, (v, s) in enumerate(zip(el.elasticity_of_R, el.short)):
        axB.text(v + 0.028, yi + 0.13, f"{v:.2f}", va="bottom", fontsize=7,
                 fontweight="bold")
        axB.text(v + 0.028, yi - 0.13, s, va="top", fontsize=6, color=META_GREY)
    axB.set_yticks(y)
    axB.set_yticklabels([f"$\\lambda_{{{s[-1]}}}$" for s in el.symbol], fontsize=8)
    axB.set_xlim(0, 0.70)
    axB.set_xticks([0, 0.2, 0.4, 0.6])
    axB.set_xlabel("Elasticity of $R$ to the weight")
    axB.set_title("A weight moves $R$ by\nits family's share", loc="left",
                  fontsize=8, pad=13)
    axB.set_ylim(-0.45, len(el) - 0.25)
    axB.tick_params(axis="y", length=0)
    # Non-atomicity carries no weight, so it cannot appear here; say so rather
    # than leaving a reader to wonder why a family from (a) is missing.
    axB.text(0.055, len(el) - 0.35, "Non-atomicity ($2p_e$)\ncarries no weight",
             fontsize=6, color=META_GREY, va="center", ha="left",
             linespacing=1.35)

    panel_letter(axA, "a")
    panel_letter(axB, "b")

    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / "fig12_risk_families.png"
    fig.savefig(out, dpi=400, bbox_inches="tight")
    fig.savefig(out.with_suffix(".pdf"), bbox_inches="tight")
    return out, fig


if __name__ == "__main__":
    o = Path(sys.argv[1]) if len(sys.argv) > 1 else RES.parent / "figures"
    p, _ = build(o)
    print(p)
