"""Regenerate the README figures with Python and Matplotlib."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "figures"
OUT.mkdir(exist_ok=True)
INK = "#122944"
SERIES = [
    ("retry", "Original", "#2554C7", "o"),
    ("diagnostic", "Diagnostic", "#007C62", "s"),
    ("fast_retry", "Short gap", "#BF4809", "^"),
]
plt.rcParams.update({"text.color": INK, "axes.labelcolor": INK, "font.size": 13,
                     "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": "#b6c6da"})


def chart(title, subtitle, height):
    fig, ax = plt.subplots(figsize=(11, height))
    fig.subplots_adjust(left=.16, right=.94, top=1-1.25/height, bottom=.82/height)
    fig.text(.04, 1-.45/height, title, fontsize=20, weight="bold")
    fig.text(.04, 1-.82/height, subtitle, fontsize=12, color="#435974")
    ax.spines[["top", "left", "right"]].set_visible(False)
    ax.tick_params(length=0, pad=9)
    ax.set_axisbelow(True)
    return fig, ax


def timeline():
    log = ROOT / "docs/verification/e951ff3/replay.txt"
    traces = {}
    for line in log.read_text().splitlines():
        if line.endswith(".asm"):
            edges = traces[line[:-4]] = []
        elif line.startswith("EDGE "):
            _, time, level = line.split()
            assert int(level) == len(edges) % 2
            edges.append(int(time))
    fig, ax = chart("Three missed requests, then a reply",
                    "Routed simulation at 25 MHz. Each bar spans one request. White space is idle time.", 4.7)
    for y, (name, label, color, _) in zip([2, 1, 0], SERIES):
        edges = traces[name]
        assert len(edges) == 8
        for i, (start, end) in enumerate(zip(edges[::2], edges[1::2]), 1):
            ax.barh(y, end-start, left=start, height=.51, color=color)
            ax.text((start+end)/2, y, str(i), ha="center", va="center", color="white", weight="bold")
        ax.text(end+30, y, f"{end:,} ns", va="center", color=color, weight="bold", fontsize=12)
    ax.set_yticks([2, 1, 0], [s[1] for s in SERIES])
    ax.set(xlim=(0, 3100), ylim=(-.55, 2.55), xticks=range(0, 2801, 400))
    ax.grid(axis="x", color="#dbe4ed")
    ax.set_xlabel("Time from first selection (ns)", labelpad=11)
    fig.savefig(OUT / "requests.png", dpi=160)


def capacity():
    fig, ax = chart("Which retry intervals hide a missed request?",
                    "Calculated from the program bytes. Each attempt adds three possible reply samples.", 5.7)
    for (name, label, color, marker), style in zip(SERIES, ["--", "-", ":"]):
        source = (ROOT / "examples" / (name + ".asm")).read_text()
        guard = int(next(line.split()[1] for line in source.splitlines() if line.startswith("HIGH ")))
        seen, counts = set(), []
        for misses in range(65):
            seen.update((guard + (guard + 6)*misses + sample) % 256 for sample in (3, 4, 5))
            counts.append(len(seen))
        if name == "diagnostic":
            assert counts[-2:] == [192, 192]
        attempts = range(55, 65)
        repeats = [3*n - counts[n-1] for n in attempts]
        ax.plot(attempts, repeats, color=color, linestyle=style, linewidth=3,
                marker=marker, markersize=8, label=f"{label}  (HIGH {guard})")
        ax.text(64.2, repeats[-1], str(repeats[-1]), color=color, va="center", weight="bold")
    ax.set(xlim=(54.8, 65), ylim=(-.65, 7.6), xticks=range(55, 65), yticks=range(8))
    ax.grid(axis="y", color="#dbe4ed")
    ax.set_xlabel("Attempts included", labelpad=10)
    ax.set_ylabel("Repeated timestamps", labelpad=12)
    ax.legend(loc="upper left", frameon=False, fontsize=12)
    fig.savefig(OUT / "timestamps.png", dpi=160)


if __name__ == "__main__":
    timeline()
    capacity()
