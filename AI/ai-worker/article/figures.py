"""Figure of A1: one small plot per type of change, from the weakest to the strongest change.

Usage:  python -m article.figures

The numbers behind it are in results/strength_changes_summary.csv."""

import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from article.common import RESULTS
from article.strength import cells

COLUMNS = 4
INK, MUTED, GRID = "#1d2230", "#5b6272", "#e3e6ec"
# colour, name, and widths: the thinner line lies on top, so both can be seen where they are equal
MEASURES = {"noticed": ("#d9661f", "noticed at all", 4.5, 9), "right": ("#2447b0", "right name given", 1.6, 4.5)}
WAYS = {"up": ("-", "o", True), "down": ("--", "o", False), "": ("-", "o", True)}  # line, marker, filled
TITLES = {"gain": "Volume of the mix", "eq": "Equaliser on the mix", "compression": "Compression", "reverb": "Reverb on the mix",
          "stem_gain": "Volume of a stem", "stem_eq": "Equaliser on a stem", "stem_reverb": "Reverb on a stem", "cut": "Cut",
          "part_replaced": "Replaced part", "tempo": "Tempo", "pitch": "Pitch"}
UNITS = {"tempo": "%", "pitch": "cents", "cut": "s", "part_replaced": "s", "reverb": "dB below the dry sound",
         "stem_reverb": "dB below the dry sound", "compression": "threshold, dB below the peak"}


def panel(ax: plt.Axes, rows: list[dict[str, str]], strengths: tuple[float, ...]) -> None:
    places = range(len(strengths))
    for measure, (colour, _, width, size) in MEASURES.items():
        for way in dict.fromkeys(r["direction"] for r in rows):
            line, marker, filled = WAYS[way]
            here = {float(r["strength"]): r for r in rows if r["direction"] == way}
            share, low, high = ([100 * float(here[float(s)][name]) for s in strengths] for name in
                                (measure, f"{measure}_low95", f"{measure}_high95"))
            ax.fill_between(places, low, high, color=colour, alpha=0.1, linewidth=0)
            ax.plot(places, share, line, marker=marker, color=colour, markerfacecolor=colour if filled else "white",
                    linewidth=width, markersize=size, clip_on=False, zorder=3)
    ax.axhline(90, color=MUTED, linewidth=0.8, linestyle=":")
    ax.set_xticks(places, [f"{s:g}" for s in strengths])
    ax.set_ylim(0, 100)
    ax.set_yticks((0, 50, 90, 100), ("0", "50", "90", ""))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def main() -> None:
    with (RESULTS / "strength_changes_summary.csv").open(encoding="utf-8") as f:
        table = list(csv.DictReader(f))
    panels = dict.fromkeys((kind, ratio) for kind, _, ratio, _ in cells())
    strengths = {(kind, ratio): s for kind, _, ratio, s in cells()}
    height = -(-(len(panels) + 1) // COLUMNS)
    fig, axes = plt.subplots(height, COLUMNS, figsize=(13, 2.7 * height))
    for ax, (kind, ratio) in zip(axes.flat, panels, strict=False):
        rows = [r for r in table if r["type"] == kind and r["ratio"] == str(ratio)]
        panel(ax, rows, strengths[kind, ratio])
        ax.set_title(TITLES[kind] + (f", ratio {ratio}:1" if ratio else ""), fontsize=10, color=INK, loc="left")
        ax.set_xlabel(UNITS.get(kind, "dB"), fontsize=8, color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("% of pairs", fontsize=8, color=MUTED)
    for ax in axes.flat[len(panels):]:
        ax.axis("off")
    handles = [Line2D([], [], color=c, linewidth=w, marker="o", markersize=size, label=name) for c, name, w, size in MEASURES.values()]
    handles += [Line2D([], [], color=MUTED, linewidth=2, marker="o", label="louder, faster or higher; or no direction"),
                Line2D([], [], color=MUTED, linewidth=2, linestyle="--", marker="o", markerfacecolor="white", label="quieter, slower or lower"),
                Line2D([], [], color=MUTED, linewidth=0.8, linestyle=":", label="90 %"),
                plt.Rectangle((0, 0), 1, 1, color=MUTED, alpha=0.15, label="95 % range over songs")]
    axes.flat[len(panels)].legend(handles=handles, loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(RESULTS / "strength_changes.png", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
