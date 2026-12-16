"""Compare all three routed layouts using their archived physical metrics."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
INK, GREY = "#102D4B", "#49627B"
BLUE, GREEN, RUST = "#1957BC", "#00745D", "#AE3706"
ROUTES = [("e951ff3", "V1", BLUE), ("b55303e", "V2 · first route", RUST),
          ("174e84d", "V2 · revised", GREEN)]


def render():
    fig = plt.figure(figsize=(12, 6.5))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1200), ylim=(650, 0))
    ax.axis("off")

    def label(x, y, value, size=14, color=INK, bold=False, align="left"):
        ax.text(x, y, value, fontsize=size, color=color, weight="bold" if bold else "normal",
                ha=align, va="center", family="DejaVu Sans")

    label(40, 45, "What I gained and what it cost", 22, bold=True)
    label(40, 91, "Three layouts on the same 8 × 4 footprint at 50 MHz. Longer bars show larger values.", 13, GREY)
    rows = [
        ("Core area used", "design__instance__utilization", 0.4, ".2%"),
        ("Setup margin", "timing__setup__ws", 12, ".3f"),
        ("Hold margin", "timing__hold__ws", 0.15, ".3f"),
        ("Fanout violations", "design__max_fanout_violation__count", None, ".0f"),
        ("Slew violations", "design__max_slew_violation__count", None, ".0f"),
    ]
    for i, (name, _, cap, _) in enumerate(rows):
        y = 215 + i*77
        label(40, y, name, 14, bold=True)
        if cap:
            label(40, y+26, "0 to 40%" if i == 0 else f"0 to {cap} ns", 11, GREY)
        ax.plot([40,1160], [y-34]*2, lw=1, color="#D5E0EB")
    for j, (revision, title, color) in enumerate(ROUTES):
        with (ROOT / "docs/verification" / revision / "metrics.csv").open() as f:
            metrics = dict(csv.reader(f))
        x = 420 + j*291
        label(x, 149, title, 16, color, True, "center")
        for i, (_, key, cap, fmt) in enumerate(rows):
            y = 215 + i*77
            value = float(metrics[key])
            if cap:
                assert 0 <= value <= cap
                ax.add_patch(Rectangle((x-115,y+20),230,9,color="#E5EBF2"))
                ax.add_patch(Rectangle((x-115,y+20),230*value/cap,9,color=color))
            verdict = color if cap else RUST if value else GREEN
            label(x, y, format(value, fmt) + (" ns" if i in (1,2) else ""), 15, verdict, True, "center")
    ax.plot([40,1160],[561]*2,color="#CBD8E6")
    label(40, 601, "I cleared all seven electrical violations. The remaining hold margin is the smallest of the three.", 13, INK, True)
    fig.savefig(ROOT / "docs/figures/design-tradeoffs.png", dpi=125)
    plt.close(fig)


if __name__ == "__main__":
    render()
