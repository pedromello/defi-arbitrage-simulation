"""Minimal, self-contained figure styling for the paper's figures.

Kept in-repo (rather than depending on a session-provided helper) so that
``make_fig12.py`` / ``make_fig13.py`` reproduce the published figures from a
clean checkout with nothing but matplotlib installed.
"""
import matplotlib as mpl

META_GREY = "#555555"


def apply_figure_style(sizes=(8, 7, 6)):
    """Three-step font ladder mapped to role: base / annotation / ticks."""
    base, ann, tick = sizes
    mpl.rcParams.update({
        "figure.dpi": 130,
        "savefig.dpi": 400,
        "font.family": "DejaVu Sans",
        "font.size": base,
        "axes.titlesize": base,
        "axes.labelsize": base,
        "legend.fontsize": ann,
        "xtick.labelsize": tick,
        "ytick.labelsize": tick,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 2.6,
        "ytick.major.size": 2.6,
        "axes.grid": False,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def panel_letter(ax, letter, case="lower", dx=-0.055, dy=1.045):
    """Bold panel letter, top-left, outside the axes box."""
    t = letter.lower() if case == "lower" else letter.upper()
    return ax.text(dx, dy, t, transform=ax.transAxes, fontsize=9,
                   fontweight="bold", va="bottom", ha="right")
