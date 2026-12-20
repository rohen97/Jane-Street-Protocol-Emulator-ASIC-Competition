"""Regenerate a programme footprint chart and a two-objective bank cost frontier."""

import csv
from itertools import product
from pathlib import Path
import sys
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "test")]
from v4_protocol import image  # noqa: E402
from resilience import Scenario  # noqa: E402


def figure(folder):
    with (folder / "banks.csv").open() as f:
        banks = list(csv.DictReader(f))
    measures = {
        k: [
            (int(b["entries"]), float(b["cell_area_um2"]))
            for b in banks
            if b["type"] == k
        ]
        for k in ["instruction", "event"]
    }
    rows = []
    for (i, a), (n, b) in product(*measures.values()):
        # Compare storage alone. The same quantity of bits can buy different capabilities.
        rows.append((i, n, 2 * (24 * i + 40 * n), round(2 * (a + b), 3)))
    efficient = [
        r
        for r in rows
        if not any(o[2] >= r[2] and o[3] <= r[3] and r != o for o in rows)
    ]
    with (folder / "capacity.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["instructions", "events", "bits_both_lanes", "bank_area_um2", "efficient"]
        )
        w.writerows([*r, int(r in efficient)] for r in rows)
    ink = "#142940"
    fig, ax = plt.subplots(1, 2, figsize=(12, 5))
    fig.subplots_adjust(left=0.127, right=0.96, bottom=0.20, top=0.72, wspace=0.41)
    fig.text(
        0.04,
        0.91,
        "Where would I spend more silicon?",
        fontsize=20,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.04,
        0.84,
        "On the left I counted assembled instructions. On the right I priced storage alone in a separate mapping experiment.",
        color=ink,
    )
    labels = ["SPI recovery", "DHT22", "NEC", "1-Wire ROM"]
    programmes = [Scenario(every=255, post=2).images()] + [
        image(x) for x in ["dht22", "nec", "rom"]
    ]
    for lane, col in enumerate(["#1167ad", "#119475"]):
        nums = [len(p[lane]) for p in programmes]
        y = [j + (lane - 0.5) * 0.32 for j in range(4)]
        ax[0].barh(y, nums, height=0.31, color=col, label=["A", "B"][lane])
        for j, val in zip(y, nums):
            if val:
                ax[0].text(val + 0.6, j, str(val), va="center", color=ink)
    ax[0].axvline(32, ls=":", color=ink)
    ax[0].set(
        xlim=(0, 36),
        xticks=range(0, 33, 8),
        yticks=range(4),
        yticklabels=labels,
        xlabel="Instructions used per engine   /   32 available",
    )
    ax[0].invert_yaxis()
    ax[0].legend(ncol=2, loc="center right", frameon=False)
    ax[1].scatter([r[3] / 1000 for r in rows], [r[2] for r in rows], c="#a3b2c7", s=40)
    ax[1].plot(
        *zip(*sorted((r[3] / 1000, r[2]) for r in efficient)),
        color="#7149b7",
        marker="o",
        label="Efficient on bits and area",
    )
    ax[1].scatter(
        [rows[0][3] / 1000],
        [rows[0][2]],
        c="#dd6324",
        s=90,
        zorder=3,
        label="Current bank sizes",
    )
    ax[1].set(
        ylabel="Stored bits across both engines",
        xlabel="Sum of four mapped banks (thousand µm²)",
    )
    ax[1].legend(loc="upper left", frameon=False)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
        a.spines[["bottom", "left"]].set_color("#ccdae8")
    fig.text(
        0.04,
        0.04,
        "16 combinations of instruction and event memory. This estimate excludes control, placement and wiring.",
        color=ink,
        fontsize=9,
    )
    fig.savefig(folder / "capacity.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    figure(Path(sys.argv[1]))
