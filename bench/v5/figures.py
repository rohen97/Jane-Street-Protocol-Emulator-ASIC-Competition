"""Draw both README figures from saved measurements with Matplotlib."""
import csv
import gzip
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent / "results"
INK, MUTED, GRID = "#102C42", "#435D70", "#D9E4EA"
V5, V4, DUAL, POLL = "#007764", "#C04324", "#365EC5", "#8652A6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12,
                     "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.right": False, "axes.spines.top": False,
                     "axes.spines.left": False, "axes.spines.bottom": False})


def title(fig, big, sub):
    fig.text(.048, .9, big, fontsize=21, weight="bold")
    fig.text(.05, .837, sub, fontsize=12, color=MUTED)


def chart():
    with (ROOT / "summary.csv").open() as f:
        scores = {(float(r["group"][9:-2]), r["target"]): 100 * int(r["clean"]) / int(r["n"])
                  for r in csv.DictReader(f) if r["group"].startswith("original_")
                  and r["group"].endswith("ns")}
    widths = sorted({g for g, _ in scores})
    assert len(widths) == 10
    fig, ax = plt.subplots(figsize=(12.8, 6.4))
    fig.subplots_adjust(left=.09, right=.96, top=.695, bottom=.21)
    title(fig, "What happens when the next command comes sooner?",
          "Clean exchanges at each gap   /   4,800 simulations per point   /   50 MHz system clock")
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    for key, name, c, marker, size, style in [
        ("v5", "V5", V5, "o", 10, "-"),
        ("v4", "V4", V4, "D", 5, "--"),
        ("dual", "PIO with helper", DUAL, "s", 9, "-"),
        ("pio", "PIO polling", POLL, "o", 5, "--"),
    ]:
        ax.plot(range(len(widths)), [scores[w, key] for w in widths], color=c,
                marker=marker, ms=size, mec=c, mfc="white" if size > 6 else c,
                label=name, lw=2.7, ls=style)
    ax.set_xticks(range(len(widths)), [f"{w:g}" for w in widths])
    ax.set_yticks(range(0, 101, 20), [f"{p}%" for p in range(0, 101, 20)])
    ax.tick_params(length=0, pad=9)
    ax.set_ylim(-4, 104)
    ax.set_xlim(-.15, 9.16)
    ax.set_xlabel("Time from deselection to the next command (ns)", labelpad=12, color=INK)
    ax.legend(loc="lower left", bbox_to_anchor=(-.02, 1.035), frameon=False, ncol=4,
              handlelength=3, columnspacing=2.4)
    fig.text(.05, .035, "Points mark tested gaps, spaced equally for readability. Lines connect observations. "
             "Overlapping markers mean a tie.", fontsize=10.8, color=MUTED)
    fig.savefig(ROOT / "recovery.png", dpi=150)
    plt.close(fig)


def timing():
    case = 1365
    with gzip.open(ROOT / "original-cases.csv.gz", "rt") as f:
        row = next(r for r in csv.DictReader(f) if int(r["id"]) == case)
    assert row["v4_word"] == row["v5_word"] == "1" and row["word"] == "0"
    with gzip.open(ROOT / "original-pins.csv.gz", "rt") as f:
        steps = [r for r in csv.DictReader(f) if int(r["id"]) == case]
    base = int(row["release"])
    x = [(int(r["t"])-base)*1.25 for r in steps]
    width = int(row["gap"]) * 1.25
    first = (int(row["v4_first"]) - base) * 1.25
    new = min(t for t, r in zip(x, steps) if t >= 0 and r["v5"] != "2")
    assert (width, first, new) == (5, 48.75, 4608.75)
    fig, ax = plt.subplots(figsize=(12.8, 6.3))
    fig.subplots_adjust(left=.21, right=.95, top=.73, bottom=.19)
    title(fig, "Both returned zero. Only one waited its turn.",
          "Case 1,365   /   The controller released select for 5 ns, entirely between two rising clock edges.")
    ax.axvspan(0, width, color="#FFE9AE")
    for edge in range(-40, 110):
        if (base + edge) % 16 == 8:
            ax.axvline(1.25 * edge, lw=1, color=GRID, ls="--")
    for y, label, key, c in [(3, "Select high", "bus", INK), (2, "V4 driving", "v4", V4),
                             (1, "V5 driving", "v5", V5)]:
        values = [int(r[key]) & 1 if key == "bus" else int(r[key] != "2") for r in steps]
        ax.step(x, [y+.48*v for v in values], where="post", lw=3.2, color=c)
        ax.text(-21, y+.23, label, ha="right", va="center", color=c, weight="bold")
    ax.annotate("V4 drives the old answer", xy=(first, 2.5), xytext=(first+4, 2.71),
                color=V4, weight="bold", fontsize=11, arrowprops={"arrowstyle": "-", "color": V4})
    ax.text(9, 1.17, "V5 stays quiet throughout the new command", color=V5, weight="bold")
    ax.text(9, 3.2, "The next command starts at 5 ns", color=INK)
    ax.set(xlim=(-17, 101), ylim=(.75, 3.65), yticks=[], xticks=[0, 5, 20, 40, 60, 80, 100])
    ax.tick_params(length=0)
    ax.set_xlabel("Time since deselection (ns)", labelpad=8, color=INK)
    fig.text(.05, .04, "Dashed lines mark 50 MHz rising edges. V4 drove again at 48.75 ns. "
             "V5 first drove the new reply at 4,608.75 ns, outside this window.", color=MUTED, fontsize=10.6)
    fig.savefig(ROOT / "handover.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    timing()
    chart()
