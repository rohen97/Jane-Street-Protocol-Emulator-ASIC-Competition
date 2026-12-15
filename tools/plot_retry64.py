"""Plot the checked 20 ns reply sweep from the handshake workflow."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
times = {}
with (root / "bench/as5040/retry64.csv").open(newline="") as source:
    for row in csv.DictReader(source):
        key = row["engine"], int(row["attempt"])
        assert key not in times and row["schedule"] == "short_gap"
        assert row["reply_delay_ns"] == "20" and row["reply_to_release_ns"] == "140"
        times[key] = int(row["final_release_ns"])

attempts = range(1, 65)
asic = [times["gates", n] for n in attempts]
pio = [times["pio", n] for n in attempts]
assert asic == [times["rtl", n] for n in attempts]
lead = [p - a for a, p in zip(asic, pio)]
assert lead == [40 * (n-1) for n in attempts]

blue, purple, orange, ink = "#1957C7", "#773CBC", "#B34700", "#142942"
fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                                  gridspec_kw={"height_ratios": [1.5, 1]})
fig.subplots_adjust(left=.11, right=.79, top=.79, bottom=.13, hspace=.27)
fig.text(.04, .925, "What one extra clock costs across 64 attempts", fontsize=20, weight="bold", color=ink)
fig.text(.04, .862, "25 MHz   /   PIO holds through the last test   /   A 20 ns reply   /   First select to final release", fontsize=12, color=ink)
for ax, ticks, title in [(top, [0, 10, 20, 30, 40, 50], "Total time (µs)"),
                          (bottom, [0, .8, 1.6, 2.4], "Time saved (µs)")]:
    ax.spines[:].set_visible(False)
    ax.set_yticks(ticks)
    ax.set_ylabel(title, fontsize=13, color=ink, labelpad=12)
    ax.tick_params(length=0, pad=7, labelsize=12, colors=ink)
    ax.grid(color="#DFE6EF", lw=.9)
    ax.set_axisbelow(True)
    ax.set_xlim(1, 64)
    ax.set_ylim(0, ticks[-1]*1.08)
for series, name, color, style, offset in [(pio, "RP2040 PIO", purple, "--", 10),
                                           (asic, "ASIC", blue, "-", -12),
                                           (lead, "ASIC lead", orange, "-", 0)]:
    ax = bottom if series is lead else top
    values = [v/1000 for v in series]
    ax.plot(attempts, values, color=color, lw=2.7, ls=style, marker=".", ms=4)
    ax.annotate(f"{name}   {values[-1]:.2f} µs", (64, values[-1]), xytext=(8, offset),
                textcoords="offset points", color=color, weight="bold", fontsize=12, va="center")
bottom.fill_between(attempts, [v/1000 for v in lead], color=orange, alpha=.08)
bottom.set_xticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
bottom.set_xlabel("Attempt on which the sensor first replies", color=ink, fontsize=13, labelpad=10)
fig.savefig(root / "docs/figures/retry64.png", dpi=160)
