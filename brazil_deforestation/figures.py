"""Draw the README figures from results/summary.csv.

    python -m brazil_deforestation.figures
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import rules as R
from .tables import NAMES, WINDOW_END

BLUE, ORANGE, GREY = "#2166AC", "#D9741A", "#B8B8B8"
COLOUR = {"gfw": BLUE, "mapbiomas": ORANGE}
STYLE = {"font.size": 9, "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 9,
         "legend.fontsize": 8, "legend.frameon": False, "axes.spines.top": False,
         "axes.spines.right": False, "axes.axisbelow": True, "axes.titlelocation": "left",
         "axes.titlesize": 9, "savefig.dpi": 200, "figure.constrained_layout.use": True}


def totals(s):
    order = s[(s.dataset == "gfw") & (s.biome != "Brazil")].sort_values("total_ha").biome.tolist()
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    y = np.arange(len(order))
    for shift, (k, name) in zip((0.2, -0.2), NAMES.items()):
        v = s[s.dataset == k].set_index("biome").total_ha.reindex(order) / 1e6
        ax.barh(y + shift, v, 0.38, color=COLOUR[k], label=name, hatch="" if k == "gfw" else "///",
                edgecolor="white", linewidth=0.5)
        for yy, value in zip(y + shift, v):
            ax.text(value + 0.15, yy, f"{value:.1f}", va="center", fontsize=8)
    ax.set_yticks(y, order)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(f"Area cleared {R.START} to {R.END} (million hectares)")
    ax.grid(axis="x", color="#E6E6E6", lw=0.6)
    ax.legend(loc="lower right")
    return fig


def cropland(s):
    order = s[(s.dataset == "mapbiomas") & (s.biome != "Brazil")].sort_values(
        "cropland_within_3_years_percent").biome.tolist()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), sharex=True, sharey=True)
    y = np.arange(len(order))
    for ax, (k, name) in zip(axes, NAMES.items()):
        t = s[s.dataset == k].set_index("biome").reindex(order)
        a, b = t.cropland_same_year_percent, t.cropland_within_3_years_percent
        ax.hlines(y, a, b, color=GREY, lw=2)
        ax.plot(a, y, "o", mfc="white", mec=COLOUR[k], mew=1.5, ms=6,
                label=f"Same year ({R.START} to {R.END})")
        ax.plot(b, y, "o", color=COLOUR[k], ms=6, label=f"Within 3 years ({R.START} to {WINDOW_END})")
        ax.set_title(name)
        ax.set_yticks(y, order)
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Cleared area that became cropland (%)")
        ax.grid(axis="x", color="#E6E6E6", lw=0.6)
        ax.legend(loc="lower right", handletextpad=0.3)
    axes[0].set_xlim(left=-1)
    return fig


def before(s):
    g = s[(s.dataset == "gfw") & (s.biome != "Brazil")].sort_values("total_ha").set_index("biome")
    natural = 100 * g.was_natural_ha / g.total_ha
    planted = 100 * g.was_planted_forest_ha / g.total_ha
    parts = [("Natural vegetation", natural, "#2E7D4F", ""),
             ("Planted forest", planted, ORANGE, "///"),
             ("Farmland and other", 100 - natural - planted, GREY, "")]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    left = np.zeros(len(g))
    for name, v, colour, hatch in parts:
        ax.barh(g.index, v, 0.62, left=left, color=colour, hatch=hatch, edgecolor="white",
                linewidth=0.5, label=name)
        left += v.to_numpy()
    ax.set_xlim(0, 100)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Global Forest Watch loss, by MapBiomas land cover the year before (%)")
    fig.legend(loc="outside upper center", ncols=3)
    return fig


FIGURES = {"totals": totals, "cropland": cropland, "before": before}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results", type=Path, default=Path("results"))
    a = p.parse_args()
    s = pd.read_csv(a.results / "summary.csv")
    with plt.rc_context(STYLE):
        for name, draw in FIGURES.items():
            fig = draw(s)
            fig.savefig(a.results / f"{name}.png")
            plt.close(fig)
            print(a.results / f"{name}.png")


if __name__ == "__main__":
    main()
