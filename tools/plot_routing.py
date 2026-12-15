"""Compare total routed length per net in the two V2 flow reports."""
import argparse
import csv
import io
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/verification/v2/route-lengths.csv"
OUTPUT = ROOT / "docs/figures/v2-routing.png"


def lengths(path):
    with ZipFile(path) as archive:
        report, = [n for n in archive.namelist() if n.endswith("/wire_lengths.csv")]
        rows = csv.DictReader(io.StringIO(archive.read(report).decode("utf8")))
        values = []
        # LibreLane writes engineering units in the length_um field.
        for row in rows:
            value = row["length_um"]
            unit = {"mm": 1000, "µm": 1, "nm": 0.001}[value[-2:]]
            values.append(round(float(value[:-2])*unit, 6))
    return values


def collect(logs):
    first, second = map(lengths, logs)
    with DATA.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["threshold_um", "b55303e_above", "174e84d_above"])
        for threshold in range(0, 1101, 25):
            writer.writerow([threshold, sum(x > threshold for x in first),
                             sum(x > threshold for x in second)])


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with DATA.open(encoding="utf8") as f:
        table = {int(t): (int(a), int(b)) for t, a, b in list(csv.reader(f))[1:]}
    assert table[300] == (903, 12) and table[600] == (151, 1)
    navy, muted, red, green = "#102D4B", "#49627B", "#AE3706", "#00745D"
    fig, ax = plt.subplots(figsize=(12.8, 6.7))
    fig.subplots_adjust(left=.105, bottom=.235, right=.955, top=.78)
    fig.text(.047, .914, "How many long connections remain?", color=navy,
             fontsize=21, weight="bold")
    fig.text(.047, .846, "I counted every net longer than each threshold, including clock nets.",
             color=muted, fontsize=13.5)
    ax.set_xlim(150, 800)
    ax.set_ylim(0, 1900)
    ax.set_xticks([150, 200, 300, 400, 500, 600, 700, 800])
    ax.set_yticks(range(0, 1801, 300))
    ax.set_ylabel("Number of nets", size=12, color=navy, labelpad=14)
    ax.set_xlabel("Total routed length per net (µm)", size=12, color=navy, labelpad=10)
    ax.tick_params(labelsize=11, colors=muted, length=0, pad=7)
    ax.spines[:].set_visible(False)
    ax.grid(axis="y", color="#D5E0EB", lw=1)
    ax.axvline(300, color="#7A91AA", ls=":", lw=1.8)
    x = [v for v in table if 150 <= v <= 800]
    for i, (name, color, style) in enumerate([
            ("First route", red, "-"), ("Revised route", green, "--")]):
        ax.plot(x, [table[v][i] for v in x], lw=3, color=color, ls=style, label=name)
        ax.scatter([300], [table[300][i]], color=color, s=75, zorder=3, clip_on=False)
    ax.legend(loc="upper right", frameon=False, fontsize=12, labelcolor=navy)
    ax.text(314, 940, "903 nets", size=13, weight="bold", color=red)
    ax.text(314, 107, "12 nets", size=13, weight="bold", color=green)
    fig.text(.047, .047, "Both layouts use the same RTL. Extra buffers raised core use from 32.04% to 34.80%.",
             color=navy, fontsize=13)
    fig.savefig(OUTPUT, dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, nargs=2, help="original and revised GDS_logs.zip")
    args = parser.parse_args()
    if args.logs:
        collect(args.logs)
    plot()
