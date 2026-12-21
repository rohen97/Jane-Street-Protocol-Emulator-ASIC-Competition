"""Make V5 layout views from the routed geometry, never from guessed blocks.

With --archives, audit and compact the two original build ZIPs. Without it,
redraw the figures from the checked-in numeric arrays. All geometry is in nm.
"""

from argparse import ArgumentParser
import csv
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import numpy as np  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
DIE = (1724160, 710640)
# IHP sg13cmos5l.map, drawing datatype 0, in ascending layer order.
METAL = {8: "#5188c8", 10: "#44e5df", 30: "#ffbd53", 50: "#ff6783"}
NAVY, INK, MUTED = "#071c33", "#112c45", "#49627a"
A, B, PATH = "#007660", "#3556b6", "#ca3c27"


def extract(archives, target):
    import gdstk

    def read(archive, name, digest):
        with ZipFile(archives / archive) as z:
            data = z.read(name)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} does not match the V5 route at d317613")
        return data

    layout = read(
        "GDS_logs.zip",
        "runs/wokwi/final/def/tt_um_rohen_engine.def",
        "a5958af31a5b3f04f8a68d3a7be7cecc870611f4a4ac12efe34b002d2feaadb9",
    ).decode()
    timing = read(
        "GDS_logs.zip",
        "runs/wokwi/56-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt",
        "2d0f2816d0d018ef49465869e1593b406199f504032a0bb7677f4504fa224c20",
    ).decode()
    gds = read(
        "tt_submission.zip",
        "tt_submission/tt_um_rohen_engine.gds",
        "437bf5d1c66853e4ef07f6450ca3dd12009089f06993986054abab800ddc2308",
    )
    data = {}
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "v5.gds"
        file.write_bytes(gds)
        (top,) = gdstk.read_gds(file, unit=1e-6).top_level()
        assert top.name == "tt_um_rohen_engine"
        assert np.allclose(top.bounding_box(), [(0, 0), np.array(DIE) / 1000])
        for layer in METAL:
            polys = top.get_polygons(
                layer=layer, datatype=0, depth=0, include_paths=True
            )
            # Store flattened polygon vertices and lengths. Delta coding keeps
            # the snapshot small while retaining each original grid coordinate.
            data[f"length{layer}"] = np.array([p.size for p in polys], dtype=np.uint16)
            xy = np.concatenate([p.points for p in polys])
            nm = np.rint(xy * 1000).astype(np.int32)
            assert np.max(np.abs(xy * 1000 - nm)) < 0.001
            data[f"metal{layer}"] = np.diff(
                nm, axis=0, prepend=np.zeros((1, 2), dtype=np.int32)
            )
            print("GDS layer", layer, len(polys), "top-level polygons including paths")
    assert "UNITS DISTANCE MICRONS 1000" in layout
    comp = layout.split("\nCOMPONENTS ")[1].split("END COMPONENTS")[0]
    location = {
        u: (int(x), int(y))
        for u, x, y in re.findall(
            r"- (\S+) \S+ .*?\+ (?:PLACED|FIXED) \( (\d+) (\d+)", comp
        )
        if not u.startswith("FILLER_")
    }
    assert len(location) == 24294
    netlist = layout.split("\nNETS ")[1].split("END NETS")[0]
    nets = {
        b.split(" ", 1)[0].replace("\\", ""): b for b in netlist.split("\n    - ")[1:]
    }
    assert len(nets) == 24280
    groups = {k: [] for k in ("program", "event", "other", "capture")}
    names = []
    for name, block in nets.items():
        for driver in re.findall(r"\( (\S+) Q \)", block.split("+ USE")[0]):
            match = re.fullmatch(
                r"ports\[(\d)\]\.machine\.(release_pipe\[[01]\]|grant\[3\])", name
            )
            if match:
                group = "capture"
                names.append((int(match[1]), match[2], driver, *location[driver]))
            elif "machine.ram" in name or "program_ram" in name:
                group = "program"
            elif "machine.events" in name:
                group = "event"
            else:
                group = "other"
            groups[group].append(location[driver])
    assert [len(a) for a in groups.values()] == [1664, 1280, 367, 6]
    data.update({k: np.array(v, dtype=np.int32) for k, v in groups.items()})
    data["origins"] = np.array(list(location.values()), dtype=np.int32)
    with (target / "capture.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["engine", "register", "instance", "origin_x_nm", "origin_y_nm"])
        for lane, name, cell, x, y in sorted(names):
            out.writerow(["AB"[lane], name, cell, x, y])

    # Highlight all segments on the worst setup data nets. Some of these
    # nets branch. This is not an estimate of propagation from path length.
    path = timing.split("Startpoint:")[1]
    assert "3.454787   slack (MET)" in path
    names = re.findall(
        r"(\S+) \(net\)", path.split("_24083_/Q")[1].split("data arrival time")[0]
    )
    assert names[0] == "ports[0].machine.index[2]" and names[-1] == "uo_out[0]"
    segments = []
    for name in names:
        before = len(segments)
        for x, y, u, v in re.findall(
            r"Metal\d+ \( (\d+) (\d+)(?: \d+)? \) \( ([*\d]+) ([*\d]+)(?: \d+)? \)",
            nets[name],
        ):
            segments.append(
                [
                    (int(x), int(y)),
                    (int(x if u == "*" else u), int(y if v == "*" else v)),
                ]
            )
        assert len(segments) > before, name
    data["path"] = np.array(segments, dtype=np.int32)
    data["start"] = np.array(location["_24083_"], dtype=np.int32)
    np.savez_compressed(target / "layout.npz", **data)
    print(len(names), "setup nets,", len(segments), "segments and branches")


def canvas(bg, height):
    fig = plt.figure(figsize=(14, height), facecolor=bg)
    return fig


def axes(fig, left, bottom, width, height, limits):
    ax = fig.add_axes([left, bottom, width, height])
    ax.set(xlim=limits[:2], ylim=limits[2:], aspect="equal")
    ax.set_axis_off()
    return ax


def draw_metal(ax, data, extent=None):
    for layer, colour in METAL.items():
        nm = np.cumsum(data[f"metal{layer}"], axis=0)
        sizes = data[f"length{layer}"]
        offsets = np.cumsum(sizes) - sizes
        for size in np.unique(sizes):
            start = offsets[sizes == size]
            polygons = nm[start[:, None].astype(int) + np.arange(size)] / 1000
            if extent:
                x0, x1, y0, y1 = extent
                lo, hi = polygons.min(axis=1), polygons.max(axis=1)
                polygons = polygons[
                    (hi[:, 0] >= x0)
                    & (lo[:, 0] <= x1)
                    & (hi[:, 1] >= y0)
                    & (lo[:, 1] <= y1)
                ]
            ax.add_collection(
                PolyCollection(
                    polygons, facecolors=colour, edgecolors="none", antialiaseds=True
                ),
                autolim=False,
            )


def metal_view(data, folder):
    fig = canvas(NAVY, 7.7)
    fig.text(
        0.039,
        0.915,
        "V5   /   The routed metal layers",
        fontsize=22,
        color="#ffffff",
        weight="bold",
    )
    fig.text(
        0.96,
        0.923,
        "IHP CMOS5L    •    8 × 4 tiles    •    1,724.16 × 710.64 µm",
        fontsize=12,
        color="#ccdef0",
        ha="right",
    )
    die = axes(fig, 0.034, 0.143, 0.932, 0.705, [0, 1724.16, 0, 710.64])
    draw_metal(die, data)
    for i, colour in enumerate(METAL.values()):
        x = 0.04 + i * 0.111
        fig.add_artist(
            Rectangle((x, 0.069), 0.016, 0.017, color=colour, transform=fig.transFigure)
        )
        fig.text(x + 0.023, 0.067, f"Metal {i + 1}", fontsize=11, color="#ffffff")
    fig.text(
        0.96,
        0.067,
        "Top-level GDS geometry   /   d317613",
        color="#ccdef0",
        fontsize=11,
        ha="right",
    )
    fig.savefig(folder / "metals.png", dpi=170)
    plt.close(fig)


def placement(data, folder, source):
    with (source / "capture.csv").open() as f:
        grants = [
            [int(r["origin_x_nm"]) / 1000, int(r["origin_y_nm"]) / 1000]
            for r in csv.DictReader(f)
            if r["register"] == "grant[3]"
        ]
    assert len(grants) == 2
    fig = canvas("white", 8.3)
    fig.text(
        0.04,
        0.916,
        "Where the six new registers landed",
        color=INK,
        weight="bold",
        fontsize=22,
    )
    fig.text(
        0.04,
        0.862,
        "Each engine gained two bits to remember an interruption and one to delay the output.",
        color=MUTED,
        fontsize=13,
    )
    die = axes(fig, 0.035, 0.14, 0.93, 0.657, [0, 1724.16, 0, 710.64])
    die.add_patch(
        Rectangle(
            (0, 0),
            1724.16,
            710.64,
            facecolor="#f6f9fc",
            linewidth=1,
            edgecolor="#c4d6e3",
        )
    )
    die.scatter(*(data["origins"].T / 1000), c="#d5e0eb", s=1.2, lw=0)
    for i, (key, label, colour) in enumerate(
        [
            ("program", "1,664 program bits", "#6053bc"),
            ("event", "1,280 event bits", "#d97408"),
            ("other", "367 other registers", "#3d7b93"),
        ]
    ):
        die.scatter(*(data[key].T / 1000), c=colour, s=6, lw=0, alpha=0.94)
        fig.text(0.04 + i * 0.242, 0.064, "●", fontsize=15, color=colour)
        fig.text(0.059 + i * 0.242, 0.066, label, fontsize=12, color=INK)
    fig.text(
        0.96, 0.066, "V5  /  Register origins", fontsize=11, color=MUTED, ha="right"
    )

    # Draw both crops at the same scale. Placement origin is not cell area.
    for lane, col, x0, y0, bottom in (
        ("B", B, 94, 603, 0.533),
        ("A", A, 387, 636, 0.283),
    ):
        x1, y1 = x0 + 74, y0 + 34
        patch = Rectangle(
            (x0, y0), 74, 34, facecolor="none", edgecolor=col, linewidth=2
        )
        die.add_patch(patch)
        die.text(
            x0 - 10,
            y0 + 17,
            lane,
            ha="right",
            va="center",
            fontsize=12,
            weight="bold",
            color=col,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1},
        )
        crop = axes(fig, 0.709, bottom, 0.24, 0.187, [x0, x1, y0, y1])
        crop.add_patch(
            Rectangle((x0, y0), 74, 34, facecolor="white", edgecolor=col, lw=2)
        )
        points = data["origins"] / 1000
        crop.scatter(*points.T, c="#d5e0eb", s=8, lw=0)
        selected = data["capture"] / 1000
        selected = selected[(selected[:, 0] > x0) & (selected[:, 0] < x1)]
        assert len(selected) == 3
        for point in selected:
            marker = "D" if list(point) in grants else "o"
            crop.scatter(
                *point, c=col, s=98, edgecolor="white", linewidth=1.2, marker=marker
            )
        crop.text(
            x0 + 3,
            y1 - 5.4,
            f"Engine {lane}",
            color=col,
            weight="bold",
            fontsize=12,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        )
    fig.text(0.71, 0.223, "●  Remember the release", fontsize=10.8, color=INK)
    fig.text(0.71, 0.18, "◆  Delay permission to drive", fontsize=10.8, color=INK)
    fig.savefig(folder / "placement.png", dpi=150)
    plt.close(fig)


def path_view(data, folder):
    fig = canvas("white", 8)
    fig.text(
        0.04,
        0.914,
        "Which signal took the longest?",
        fontsize=22,
        color=INK,
        weight="bold",
    )
    fig.text(
        0.04,
        0.856,
        "The slowest setup path carried a host read from an event index to output bit 0.",
        fontsize=12.7,
        color=MUTED,
    )
    die = axes(fig, 0.034, 0.151, 0.932, 0.67, [0, 1724.16, 0, 710.64])
    die.add_patch(
        Rectangle((0, 0), 1724.16, 710.64, facecolor="#f8fafc", edgecolor="#b4c8d7")
    )
    die.scatter(*(data["origins"].T / 1000), c="#bfcedc", s=1.45, lw=0)
    die.add_collection(LineCollection(data["path"] / 1000, colors=PATH, linewidths=1.6))
    edge = data["path"].reshape(-1, 2)
    assert [118080, 710140] in edge.tolist()
    die.scatter(
        118.08, 710.14, s=92, c=PATH, edgecolor="white", zorder=5, clip_on=False
    )
    die.annotate(
        "Output bit 0",
        (118.08, 710.14),
        (40, 565),
        color=INK,
        fontsize=12,
        weight="bold",
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 3},
        arrowprops={"arrowstyle": "-", "color": INK, "lw": 1},
    )
    x, y = data["start"] / 1000
    die.scatter(x, y, s=100, c=NAVY, edgecolor="white", zorder=4)
    die.annotate(
        "Event index",
        (x, y),
        (x + 43, y - 121),
        color=INK,
        fontsize=12,
        weight="bold",
        bbox={"facecolor": "white", "alpha": 0.95, "edgecolor": "none", "pad": 3},
        arrowprops={"arrowstyle": "-", "color": INK, "lw": 1},
    )
    die.text(
        1190,
        270,
        "3.455 ns",
        color=PATH,
        weight="bold",
        fontsize=24,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
    )
    die.text(
        1190,
        215,
        "setup margin at the slow corner",
        color=INK,
        fontsize=12,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
    )
    fig.text(
        0.04,
        0.067,
        "Red shows the 41 data nets, including branches. Grey dots mark placed cells. Filler cells are hidden.",
        fontsize=11.3,
        color=MUTED,
    )
    fig.savefig(folder / "readback.png", dpi=150)
    plt.close(fig)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument(
        "--archives", type=Path, help="folder with tt_submission.zip and GDS_logs.zip"
    )
    cli.add_argument("--out", type=Path, default=RESULTS)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = RESULTS
    if args.archives:
        extract(args.archives, args.out)
        source = args.out
    with np.load(source / "layout.npz", allow_pickle=False) as data:
        metal_view(data, args.out)
        placement(data, args.out, source)
        path_view(data, args.out)


if __name__ == "__main__":
    main()
