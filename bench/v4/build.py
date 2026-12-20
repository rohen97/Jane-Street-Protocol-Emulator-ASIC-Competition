"""Rebuild portable evidence and an offline viewer from measured waveforms."""

from collections import defaultdict
import base64
import csv
import gzip
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from audit import read
from search import GAPS, clean

HERE = Path(__file__).resolve().parent
TEAL, BLUE, ORANGE, RED, INK = "#08796e", "#4260ba", "#bb571d", "#b33b52", "#10243c"
SETS = [
    ("v3", "V3 hardware", TEAL),
    ("pio", "PIO polling", ORANGE),
    ("dual", "PIO + helper", BLUE),
]
plt.rcParams.update(
    {
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#c6d3dc",
        "axes.labelcolor": INK,
        "text.color": INK,
        "font.size": 10,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "figure.facecolor": "#ffffff",
    }
)


def explorer(rows, folder):
    signals = bytearray()
    for row in rows[180:]:
        mask = sum(
            row[target + "_" + field] << (3 * i + j)
            for i, target in enumerate(("v2", "v3", "pio", "dual", "gate"))
            for j, field in enumerate(("prefix", "quiet", "word"))
        )
        signals.extend(mask.to_bytes(2, "little"))
    tests = {}
    with (folder / "protocols.csv").open() as f:
        for line in csv.DictReader(f):
            i = int(line["case"])
            name = line["protocol"]
            bad = int(line["bad"])
            if name == "rom":
                label = "1-Wire / " + str([64, 70, 90][(i - 14) // 2]) + " us slots"
                note = (
                    "Both engines release the wire after the unsupported command."
                    if bad
                    else "Engine A sends the first 32 ROM bits. Engine B sends the remaining 32."
                )
            elif name == "nec":
                label = "NEC / " + (
                    "repeat"
                    if i == 13
                    else "address " + ["00", "80", "FF"][(i - 7) // 2]
                )
                note = (
                    "The receiver marks the repeat."
                    if i == 13
                    else "The host checks each byte against its inverse."
                )
            else:
                label = "DHT22 / " + (
                    "no response" if i == 6 else str(26 + i // 2) + " us zero"
                )
                note = (
                    "The wait expires."
                    if i == 6
                    else "The host checks the last byte against the sum of the first four."
                )
            test = tests.setdefault(
                i,
                [
                    label + (" / negative" if bad else ""),
                    int(line["clock_ns"]),
                    [],
                    note,
                ],
            )
            test[2].append([int(line[k]) for k in ("tick", "peer_low", "oe")])
    assert list(tests) == list(range(20))
    page = (HERE / "explore.fragment.html").read_text(encoding="utf8")
    return page.replace("GRID64", base64.b64encode(signals).decode()).replace(
        "/*PROTOCOLS*/[]", json.dumps(list(tests.values()), separators=(",", ":"))
    )


def viewer(rows, traces, target, folder):
    data = [dict(rows[i], edges=v) for i, v in traces.items()]
    template = (HERE / "viewer.template.html").read_text(encoding="utf8")
    assert len(data) == 340 and template.count("/*DATA*/[]") == 1
    template = template.replace(
        "</script></html>", "</script>" + explorer(rows, folder) + "</html>"
    )
    target.write_bytes(
        template.replace("/*DATA*/[]", json.dumps(data, separators=(",", ":"))).encode()
    )


def charts(folder, rows, dest):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["gap"]].append(r)
    fig, axs = plt.subplots(2, 1, figsize=(11, 7.2), height_ratios=[1.75, 1])
    fig.subplots_adjust(top=0.83, bottom=0.11, left=0.103, right=0.96, hspace=0.67)
    fig.text(0.055, 0.931, "How soon can I ask again?", weight="bold", fontsize=21)
    fig.text(
        0.055,
        0.878,
        "4,800 cases per gap. A pass needs a correct first fragment, a quiet handover and the right next word.",
    )
    ax = axs[0]
    for k, label, color in SETS:
        rate = [100 * sum(clean(r, k) for r in grouped[g]) / 4800 for g in GAPS]
        ax.plot(
            range(10),
            rate,
            lw=2.6,
            marker=dict(v3="o", pio="D", dual="s")[k],
            label=label,
            color=color,
            markersize=9 if k == "pio" else 5,
        )
    ax.set(
        ylim=(-4, 107),
        yticks=[0, 25, 50, 75, 100],
        ylabel="Clean exchanges (%)",
        xticks=range(10),
        xticklabels=[f"{g * 1.25:g}" for g in GAPS],
    )
    ax.set_xlabel("Gap in ns   /   tested settings, equally spaced")
    ax.grid(axis="y", alpha=0.24)
    ax.legend(frameon=False, ncol=3, loc="center left", bbox_to_anchor=(0.09, 0.42))
    ax = axs[1]
    m = np.array(
        [
            [
                np.mean([clean(r, "v3") for r in grouped[g] if r["phase"] == p])
                for g in GAPS
            ]
            for p in range(1, 16, 2)
        ]
    )
    assert set(m.flat) == {0.0, 1.0}
    ax.imshow(
        m, aspect="auto", cmap=LinearSegmentedColormap.from_list("signal", [RED, TEAL])
    )
    ax.set_title(
        "V3 by deselection phase   /   red failed all 600, green passed all 600",
        loc="left",
        pad=10,
    )
    ax.set(
        yticks=range(8),
        yticklabels=[f"{p}/16" for p in range(1, 16, 2)],
        xticks=range(10),
        xticklabels=[f"{g * 1.25:g}" for g in GAPS],
        ylabel="Phase (clocks)",
        xlabel="Gap in ns",
    )
    ax.tick_params(axis="y", labelsize=8)
    fig.savefig(dest / "recovery.png", dpi=160)
    plt.close(fig)

    scores = list(csv.DictReader((folder / "policies.csv").open()))
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    fig.subplots_adjust(top=0.74, bottom=0.19, left=0.105, right=0.975, wspace=0.32)
    fig.text(
        0.045, 0.905, "What I saved and what I checked", weight="bold", fontsize=20
    )
    fig.text(
        0.045,
        0.825,
        "Left   /   queries made per program.    Right   /   time until the final sample of a clean follow-up.",
    )
    ax = axs[0]
    labels = ["Exhaustive", "Grid", "Random", "First three", "Bisection", "Weighted"]
    for i, (k, label, c) in enumerate(SETS):
        q = [int(x["queries"]) for x in scores if x["program"] == k]
        assert len(q) == 6
        ax.barh(np.arange(6) + (i - 1) * 0.25, q, 0.22, color=c, label=label)
        good = np.array(
            sorted((x["last"] - x["release"]) / 800 for x in rows if clean(x, k))
        )
        axs[1].plot(
            good,
            np.arange(1, len(good) + 1) * 100 / len(good),
            c=c,
            lw=1.8,
            label=label,
        )
    ax.set(
        yticks=range(6),
        yticklabels=labels,
        xlabel="Queries",
        xticks=[0, 12000, 24000, 36000, 48000],
    )
    ax.invert_yaxis()
    axs[1].set(
        xlabel="µs after deselection", ylabel="Cumulative share of clean cases (%)"
    )
    axs[1].grid(alpha=0.18)
    fig.legend(
        *ax.get_legend_handles_labels(), ncol=3, loc="lower center", frameon=False
    )
    fig.savefig(dest / "search.png", dpi=145)
    plt.close(fig)


def main(folder, out):
    out.mkdir(parents=True, exist_ok=True)
    rows, traces = read(folder)
    for name in ["cases", "pins", "active"]:
        with (out / (name + ".csv.gz")).open("wb") as sink:
            with gzip.GzipFile(filename="", fileobj=sink, mode="wb", mtime=0) as z:
                z.write((folder / (name + ".csv")).read_bytes())
    for name in ["policies", "summary", "queries", "mapping", "banks", "protocols"]:
        if (folder / (name + ".csv")).exists():
            shutil.copyfile(folder / (name + ".csv"), out / (name + ".csv"))
    from tradeoffs import figure

    figure(out)
    viewer(rows, traces, out / "viewer.html", folder)
    charts(folder, rows[180:], out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
