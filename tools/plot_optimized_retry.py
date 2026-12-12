"""Plot the optimized 25 MHz comparison from the checked latency table."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
with (root / "bench/as5040/latency.csv").open(newline="") as source:
    runs = {r["engine"]: r for r in csv.DictReader(source)
            if r["schedule"] == "short_gap" and r["attempt"] == "4"
            and r["reply_delay_ns"] == "20"}

navy, blue, purple, amber, green = "#142842", "#1957C7", "#773CBC", "#BA4A00", "#007856"
fig, ax = plt.subplots(figsize=(12, 6.4))
fig.subplots_adjust(0, 0, 1, 1)
ax.set(xlim=(0, 1200), ylim=(640, 0))
ax.axis("off")


def text(x, y, label, color=navy, size=13, align="left", bold=False):
    ax.text(x, y, label, color=color, fontsize=size, va="center", ha=align,
            fontweight="bold" if bold else "normal")


def x(t):
    return 200 + .373*t


text(34, 40, "One clock saved per miss adds up to 120 ns", size=22, bold=True)
text(34, 82, "Optimized programs at 25 MHz   /   Time from first selection in ns   /   Low means selected")
periods, finishes = [], []
for engine, label, y, color in [("gates", "Our ASIC", 165, blue), ("pio", "RP2040 PIO", 302, purple)]:
    row = runs[engine]
    # The benchmark checks equal spacing and every edge before emitting a row.
    period, remainder = divmod(int(row["last_select_ns"]), 3)
    idle = int(row["idle_ns"])
    miss = period - idle
    finish = int(row["final_release_ns"])
    assert remainder == 0 and idle == 520 and int(row["reply_to_release_ns"]) == 140
    periods.append(period)
    finishes.append(finish)
    text(32, y+14, label, color, 15, bold=True)
    text(32, y+46, f"{period} ns cycle", size=12)
    points = [(x(0)-12, y)]
    for i in range(4):
        start = period * i
        end = start + miss if i < 3 else finish
        left, right = x(start), x(end)
        points.extend([(left, y), (left, y+52), (right, y+52), (right, y)])
        ax.fill_between([left, right], y, y+52, color="#EFF3F9" if i < 3 else "#DDF5EA")
        text(left, y-23, f"{start:,}", color, 12, "center", True)
        if i < 3:
            text((left+right)/2, y+26, f"{miss}", color, 12, "center", True)
            text((right+x(start+period))/2, y+25, "520 idle", size=11, align="center")
            if engine == "pio":
                ax.fill_between([x(end-40), right], y, y+52, color="#FFB365")
        else:
            text(right, y+78, f"{finish:,} ns", green, 13, "center", True)
    points.append((x(2500), y))
    ax.plot(*zip(*points), color=color, lw=3, solid_joinstyle="miter")

assert periods == [720, 760] and finishes == [2320, 2440]
ax.add_patch(plt.Rectangle((35, 417), 19, 19, color="#FFB365"))
text(68, 427, "Extra PIO clock on each miss (40 ns)", amber, 13, bold=True)
ax.add_patch(plt.Rectangle((664, 417), 19, 19, color="#DDF5EA", ec=green))
text(697, 427, "Successful request (160 ns each)", green, 13, bold=True)
ax.axhline(464, .03, .97, color="#CED8E4")
text(34, 503, "ASIC LEAD AT EACH REQUEST START", size=12, bold=True)
for i in range(4):
    left = 36 + i*290
    text(left, 546, f"Request {i+1}", size=13)
    text(left, 589, f"{i*(periods[1]-periods[0])} ns", blue, 20, bold=True)
fig.savefig(root / "docs/figures/optimized-retry.png", dpi=160)
