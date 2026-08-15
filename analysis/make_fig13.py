"""Fig. 13 -- which parameters drive R, and how robust the ranking is.

(a) Sobol total-order indices over the nominal box, with the first-order part
    shown inside each bar so the interaction share is visible.
(b) The same ranking recomputed over a narrow and a wide box: a robustness
    check on the ranking, which is the claim the paper makes.

Run:  python analysis/make_fig13.py [outdir]
"""
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from figure_style_local import META_GREY, apply_figure_style, panel_letter  # noqa: E402

RES = Path(__file__).parent / "results"

# Parameter display names, in the paper's notation.  Weights share the colour
# scheme of Fig. 12 so a reader can carry the families across figures.
PNAME = {
    "T": "$T$  block time, leg 1",
    "T2_over_T": "$T_2/T$  leg-2 duration",
    "sigma1": "$\\sigma_1$  volatility, leg 1",
    "sigma2": "$\\sigma_2$  volatility, leg 2",
    "tau": "$\\tau$  competition rate",
    "p_e": "$p_e$  failure probability",
    "depth_ratio": "$V/D$  depth ratio",
    "l1": "$\\lambda_1$  drift weight",
    "l2": "$\\lambda_2$  slippage weight",
    "l3": "$\\lambda_3$  competition weight",
}
FAMCOL = {"l1": "#1F5FA8", "sigma1": "#1F5FA8", "sigma2": "#1F5FA8",
          "T": "#1F5FA8", "T2_over_T": "#1F5FA8",
          "l2": "#C77A0A", "depth_ratio": "#C77A0A",
          "l3": "#7B2D8E", "tau": "#7B2D8E",
          "p_e": "#4A4A4A"}


def build(outdir: Path):
    nom = pd.read_csv(RES / "sobol_nominal.csv").set_index("parameter")
    nar = pd.read_csv(RES / "sobol_narrow.csv").set_index("parameter")
    wid = pd.read_csv(RES / "sobol_wide.csv").set_index("parameter")

    order = nom.ST.sort_values().index.tolist()
    nom = nom.loc[order]

    apply_figure_style(sizes=(8, 7, 6))
    fig = plt.figure(figsize=(7.16, 3.15))
    gsp = fig.add_gridspec(1, 2, width_ratios=[1.42, 1.0], wspace=0.62)
    axA, axB = fig.add_subplot(gsp[0]), fig.add_subplot(gsp[1])

    # -- (a) total-order with first-order inset ---------------------------
    y = np.arange(len(nom))
    col = [FAMCOL[p] for p in nom.index]
    axA.barh(y, nom.ST, 0.62, color=col, alpha=0.34, edgecolor="none")
    axA.barh(y, nom.S1, 0.62, color=col, edgecolor="none")
    axA.errorbar(nom.ST, y, xerr=nom.ST_conf, fmt="none", ecolor="#333333",
                 elinewidth=0.7, capsize=1.6)
    for yi, (s1, st) in enumerate(zip(nom.S1, nom.ST)):
        axA.text(st + 0.021, yi, f"{st:.2f}", va="center", fontsize=6.2)
    axA.set_yticks(y)
    axA.set_yticklabels([PNAME[p] for p in nom.index], fontsize=6.4)
    axA.set_xlim(0, 0.345)
    axA.set_xlabel("Sobol index (variance share of $R$)")
    axA.set_title("Four parameters carry most of the variance",
                  loc="left", fontsize=8, pad=10)
    axA.margins(y=0.05)
    axA.tick_params(axis="y", length=0)
    # One annotation explains the two-tone encoding; no second legend needed.
    axA.text(0.985, 0.055, "solid = first order\npale = total (with interactions)",
             transform=axA.transAxes, ha="right", va="bottom", fontsize=5.9,
             color=META_GREY, linespacing=1.35)

    # -- (b) rank robustness across boxes ---------------------------------
    boxes = [("narrow", nar), ("nominal", nom), ("wide", wid)]
    rank = {n: d.ST.rank(ascending=False) for n, d in boxes}
    xs = np.arange(3)
    for p in nom.index:
        rr = [rank[n][p] for n, _ in boxes]
        axB.plot(xs, rr, "-o", color=FAMCOL[p], markersize=3.4, linewidth=1.0,
                 alpha=0.9 if rr[1] <= 4 else 0.42)
    # Direct-label the top four at both ends; the rest stay unlabelled but
    # visible, since the claim is about the leaders' stability.
    for p in nom.index:
        if rank["nominal"][p] <= 4:
            axB.text(-0.09, rank["narrow"][p], PNAME[p].split("  ")[0],
                     ha="right", va="center", fontsize=6.4, color=FAMCOL[p])
            axB.text(2.09, rank["wide"][p], PNAME[p].split("  ")[0],
                     ha="left", va="center", fontsize=6.4, color=FAMCOL[p])
    axB.set_xticks(xs)
    axB.set_xticklabels(["narrow\n$\\pm$25%", "nominal", "wide\n$\\pm$100%"],
                        fontsize=6.4)
    axB.set_xlim(-0.62, 2.62)
    axB.invert_yaxis()
    axB.set_ylabel("Rank by total-order index")
    axB.set_yticks([1, 3, 5, 7, 9])
    # Claim verified against the data before wording it: the top-4 MEMBERSHIP
    # is identical in all three boxes; only lambda_1 and sigma_2 exchange
    # positions 2 and 3 in the wide box.  The title says exactly that.
    axB.set_title("The same four lead in every box", loc="left",
                  fontsize=8, pad=10)
    axB.text(0.0, 1.005, "($\\lambda_1$, $\\sigma_2$ swap 2nd/3rd when widened)",
             transform=axB.transAxes, fontsize=6, color=META_GREY, va="bottom")
    axB.spines["bottom"].set_visible(False)
    axB.tick_params(axis="x", length=0)

    panel_letter(axA, "a", dx=-0.30)
    panel_letter(axB, "b", dx=-0.20)

    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / "fig13_parameter_sensitivity.png"
    fig.savefig(out, dpi=400, bbox_inches="tight")
    fig.savefig(out.with_suffix(".pdf"), bbox_inches="tight")
    return out, fig


if __name__ == "__main__":
    o = Path(sys.argv[1]) if len(sys.argv) > 1 else RES.parent / "figures"
    p, _ = build(o)
    print(p)
