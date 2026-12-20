"""Read the frozen DEF and slow-corner STA path. No guessed cell ownership."""

import argparse
from collections import defaultdict, Counter
import csv
import gzip
from hashlib import sha256
import math
from pathlib import Path
import random
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np

W, H = 1724.16, 710.64
CATEGORIES = {
    "A signals": "#007fbc",
    "B signals": "#1a9769",
    "Programme storage": "#8752ca",
    "Event storage": "#f19723",
    "Recovery": "#df3657",
    "Host / other state": "#64748b",
}
INK = "#12263d"


def read(directory, filename):
    p = directory / filename
    raw = (
        p.read_bytes()
        if p.exists()
        else gzip.decompress(Path(str(p) + ".gz").read_bytes())
    )
    hashes = {
        "tt_um_rohen_engine.def": "ae3f4fe1bf7a581f1610c1ede756191a44a160a3b582f4b8891cdbafbee9a291",
        "max.rpt": "239bb7b0c7f8e2b9cb65034d50eadcb549583a59e469d2e9a5c783c48ae10b46",
    }
    assert sha256(raw).hexdigest() == hashes[filename]
    return raw.decode()


def label(net):
    if "machine.ram" in net or "program_ram" in net:
        return "Programme storage"
    if "machine.events" in net:
        return "Event storage"
    if re.search(r"machine\.(recover|guarded|grant|in_frame|resume_pc)", net):
        return "Recovery"
    if net.startswith("ports[0]"):
        return "A signals"
    if net.startswith("ports[1]"):
        return "B signals"
    return "Host / other state"


def layout(directory):
    s = read(directory, "tt_um_rohen_engine.def")
    assert "UNITS DISTANCE MICRONS 1000" in s and "1724160 710640" in s
    cells = s.split("\nCOMPONENTS ")[1].split("END COMPONENTS")[0]
    coords = {}
    types = {}
    for name, typ, x, y in re.findall(
        r"- (\S+) (\S+) .*?\+ (?:PLACED|FIXED) \( (\d+) (\d+)", cells
    ):
        if name.startswith("FILLER_"):
            continue
        coords[name] = (int(x) / 1000, int(y) / 1000)
        types[name] = typ
    net_section = s.split("\nNETS ")[1].split("END NETS")[0]
    labels, connections, paths, fanout = {}, {}, {}, {}
    for block in net_section.split("\n    - ")[1:]:
        name = block.split(" ", 1)[0].replace("\\", "")
        pins = re.findall(r"\( (\S+) (\w+) \)", block.split("+ USE")[0])
        conn = [u for u, p in pins if u in coords]
        for u, p in pins:
            if p == "Q" and u in coords:
                labels[u] = label(name)
        connections[name] = conn
        fanout[name] = max(len(conn) - 1, 0)
        segments = []
        for a, b, c, d in re.findall(
            r"Metal\d+ \( (\d+) (\d+)(?: \d+)? \) \( ([*\d]+) ([*\d]+)(?: \d+)? \)",
            block,
        ):
            x, y = int(a) / 1000, int(b) / 1000
            segments.append(
                (
                    (x, y),
                    (
                        x if c == "*" else int(c) / 1000,
                        y if d == "*" else int(d) / 1000,
                    ),
                )
            )
        paths[name] = segments
    assert len(paths) == 24565 and len(labels) > 3000
    sta = read(directory, "max.rpt").split("Startpoint:")[1]
    assert "2.675123   slack" in sta
    critical = re.findall(
        r"(\S+) \(net\)", sta.split(" _24155_/Q ")[1].split("data arrival time")[0]
    )
    assert critical[-1] == "uo_out[3]" and all(n in paths for n in critical)
    return coords, types, labels, connections, paths, fanout, critical


def proxy_search(coords, types, labels, conn, protected, folder):
    # Explore swaps between two instances of the SAME cell master. This
    # objective only sees bounding boxes of instance origins. Never emit DEF.
    incident = defaultdict(set)
    fixed = set()
    for n, cells in conn.items():
        if n in protected:
            fixed.update(cells)
        for u in cells:
            incident[u].add(n)
    pools = defaultdict(list)
    for u, group in labels.items():
        if u not in fixed and group in ("Event storage", "Programme storage"):
            pools[types[u]].append(u)
    positions = coords.copy()

    def cost(net):
        points = [positions[x] for x in conn[net]]
        if len(points) < 2:
            return 0.0
        xs, ys = zip(*points)
        return max(xs) - min(xs) + max(ys) - min(ys)

    baseline = sum(map(cost, conn))
    stats = []
    for mode in ["random", "local", "bandit"]:
        positions = coords.copy()
        rng = random.Random(1024)
        count = [0] * 3
        reward = [0.0] * 3
        accepted = 0
        for t in range(600):
            if mode == "bandit":
                arm = max(
                    range(3),
                    key=lambda a: (
                        reward[a] / max(1, count[a])
                        + math.sqrt(2 * math.log(t + 2) / max(1, count[a]))
                    ),
                )
            else:
                arm = 0 if mode == "random" else 2
            pool = max(pools.values(), key=len)
            u = rng.choice(pool)
            others = rng.sample(pool, [1, 8, 48][arm])
            v = min(others, key=lambda x: math.dist(positions[u], positions[x]))
            nets = incident[u] | incident[v]
            before = sum(map(cost, nets))
            positions[u], positions[v] = positions[v], positions[u]
            gain = before - sum(map(cost, nets))
            count[arm] += 1
            if gain > 1e-6:
                reward[arm] += min(1.0, gain / 10)
                accepted += 1
            else:
                positions[u], positions[v] = positions[v], positions[u]
        stats.append(
            [
                mode,
                600,
                len(pool),
                accepted,
                round(baseline, 3),
                round(sum(map(cost, conn)), 3),
                *count,
            ]
        )
    with (folder / "placement.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "policy trials pool accepted before_um after_um global medium local".split()
        )
        w.writerows(stats)
    print(stats)


def plot(directory, folder):
    folder.mkdir(exist_ok=True, parents=True)
    coords, types, labels, conn, paths, fanout, critical = layout(directory)
    proxy_search(coords, types, labels, conn, critical, folder)
    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": INK,
            "axes.titlecolor": INK,
            "axes.titleweight": "bold",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#ccd7e0",
        }
    )

    def die(ax):
        ax.set(xlim=(0, W), ylim=(0, H), aspect="equal")
        ax.axis("off")
        ax.add_patch(
            Rectangle(
                (0, 0),
                W,
                H,
                edgecolor="#94a3b8",
                facecolor="#f7fafc",
                lw=1,
                zorder=0,
                clip_on=False,
            )
        )

    def dots(ax):
        die(ax)
        ax.scatter(*zip(*coords.values()), s=0.55, c="#cbd5e1", alpha=0.68)

    fig, ax = plt.subplots(figsize=(13, 6.7))
    fig.subplots_adjust(top=0.84, bottom=0.12, left=0.03, right=0.97)
    dots(ax)
    key = []
    for group, c in CATEGORIES.items():
        items = [coords[x] for x in labels if labels[x] == group]
        if not items:
            continue
        ax.scatter(
            *zip(*items),
            s=18 if group == "Recovery" else 7,
            c=c,
            linewidths=0,
            zorder=5 if group == "Recovery" else 3,
        )
        key.append(
            Line2D([], [], marker="o", ls="", color=c, label=f"{group}  {len(items):,}")
        )
    fig.text(0.033, 0.926, "Where the state lives", fontsize=20, weight="bold")
    fig.text(
        0.033,
        0.878,
        "V3 routed layout   /   1,724 × 711 µm   /   One dot per named Q output. Grey background shows other non-filler cells.",
    )
    fig.legend(
        handles=key,
        loc="lower center",
        ncol=3,
        frameon=False,
        fontsize=10,
        bbox_to_anchor=(0.5, 0.012),
    )
    fig.savefig(folder / "floorplan.png", dpi=150)
    plt.close(fig)
    print(Counter(labels.values()))
    # Attribute wire length at ~2 µm intervals. A density proxy has no track capacity denominator.
    xbins, ybins = 72, 30

    def hist(xy, weights=None):
        return np.histogram2d(
            *zip(*xy), bins=(xbins, ybins), range=[[0, W], [0, H]], weights=weights
        )[0].T

    lengths = {}
    heat = np.zeros((ybins, xbins))
    for net, segs in paths.items():
        total = 0.0
        for (x, y), (u, v) in segs:
            length = abs(x - u) + abs(y - v)
            total += length
            dx, dy = W / xbins, H / ybins
            if y == v:
                a, b = sorted((x, u))
                for i in range(int(a / dx), min(xbins, 1 + int(b / dx))):
                    heat[min(ybins - 1, int(y / dy)), i] += min((i + 1) * dx, b) - max(
                        i * dx, a
                    )
            else:
                assert x == u
                a, b = sorted((y, v))
                for j in range(int(a / dy), min(ybins, 1 + int(b / dy))):
                    heat[j, min(xbins - 1, int(x / dx))] += min((j + 1) * dy, b) - max(
                        j * dy, a
                    )
        lengths[net] = total
    assert abs(heat.sum() - sum(lengths.values())) < 1
    loads = defaultdict(list)
    for n, us in conn.items():
        for u in us:
            loads[u].append(fanout[n])
    pressure = np.zeros_like(heat)
    counts = np.zeros_like(heat)
    for u, (x, y) in coords.items():
        j, i = int(y / H * ybins), int(x / W * xbins)
        pressure[j, i] += sum(loads[u])
        counts[j, i] += len(loads[u])
    pressure = pressure / np.maximum(counts, 1)
    fig, axs = plt.subplots(3, 2, figsize=(14, 10))
    fig.subplots_adjust(
        top=0.88, bottom=0.075, left=0.042, right=0.98, hspace=0.51, wspace=0.14
    )
    fig.text(
        0.042, 0.95, "Five views of the routed circuit", fontsize=21, weight="bold"
    )
    fig.text(
        0.042,
        0.913,
        "Same die and orientation throughout. Each heatmap uses its own scale. Dark colours indicate lower values.",
    )
    for a, data, title, colour in zip(
        axs.flat,
        [hist(coords.values()), heat, pressure],
        [
            "01   Cell origins per bin",
            "02   Routed metal length per bin (µm)",
            "03   Mean fanout per connected pin",
        ],
        ["viridis", "magma", "cividis"],
    ):
        a.imshow(
            data,
            origin="lower",
            extent=[0, W, 0, H],
            cmap=colour,
            aspect="auto",
            vmin=0,
        )
        a.set_title(f"{title}     0 – {data.max():,.1f}", loc="left", fontsize=11)
        a.axis("off")
    ax = axs[1, 1]
    dots(ax)
    ax.add_collection(
        LineCollection(
            [seg for n in critical for seg in paths[n]],
            colors="#d62957",
            linewidths=1.2,
        )
    )
    ax.set_title(
        "04   Slowest setup path   /   readback to uo_out[3]", loc="left", fontsize=11
    )
    ax = axs[2, 0]
    ax.hist(list(lengths.values()), bins=60, color="#007fbc")
    ax.set_yscale("log")
    ax.set_title("05   Routed length per net   /   log count", loc="left", fontsize=11)
    ax.set_xlabel("µm")
    ax = axs[2, 1]
    ax.axis("off")
    ax.text(0, 0.92, "How I read these maps", weight="bold", fontsize=13)
    ax.text(
        0,
        0.78,
        "A crowded bin tells me where to investigate. It cannot tell me\\nif the router ran out of tracks. The map counts signal routes\\nacross layers and excludes power distribution.\\n\\nRed includes branches on each data net on the first slow-corner\\npath. The path met setup with 2.675 ns to spare.\\n\\nLoad counts use internal connected pins minus one per net.".replace(
            "\\n", "\n"
        ),
        va="top",
        linespacing=1.4,
        fontsize=10,
    )
    fig.savefig(folder / "physical.png", dpi=145)
    plt.close(fig)
    print(
        "Total extracted µm",
        sum(lengths.values()),
        "max",
        max(lengths.values()),
        "critical",
        critical,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("inputs", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    plot(args.inputs, args.output)
