"""Illustrate the measured edge intervals for a clean and a damaged frame."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
with (root / "docs/verification/e951ff3/sent.csv").open(newline="") as source:
    rows = {int(r["extended_pulse"]): r for r in csv.DictReader(source)
            if r["payload"] == "0x12345"}


def edges(row):
    times = [int(row[f"stamp{i}"]) for i in range(9)]
    return [t - times[0] for t in times]


clean, damaged = edges(rows[0]), edges(rows[3])
assert rows[3]["first_frame"] == "CRC mismatch" and damaged[3] == clean[3] + 1
ink, light = "#142842", "#466079"
blue, teal, plum, orange = "#1957C7", "#00745D", "#703BAC", "#B43A0B"
fig, ax = plt.subplots(figsize=(12, 5.25))
fig.subplots_adjust(0, 0, 1, 1)
ax.set(xlim=(0, 1200), ylim=(525, 0))
ax.axis("off")


def label(x, y, value, size=13, color=ink, align="left", bold=False):
    ax.text(x, y, value, fontsize=size, color=color, ha=align, va="center",
            fontweight="bold" if bold else "normal")


label(38, 38, "One extra tick changes the reading", 22, bold=True)
label(39, 79, "SENT fast channel   /   4 µs per tick   /   Falling edges measured on the routed design in simulation", 12, light)
fields = ["Sync", "Status", "Data 1", "Data 2", "Data 3", "Data 4", "Data 5", "CRC"]
colors = [blue, plum] + [teal] * 5 + [orange]
scale = 1100 / clean[-1]
for i, (a, b) in enumerate(zip(clean, clean[1:])):
    left, right = 48 + a * scale, 48 + b * scale
    mid = (left + right) / 2
    color = colors[i]
    ax.fill_between([left, right], 112, 259, color=color, alpha=.07, lw=0)
    label(mid, 135, fields[i], 11, color, "center", True)
    label(mid, 234, f"{b-a}", 15, color, "center", True)
    # The test independently checks the five-tick low width of every TX pulse.
    ax.plot([left, left, left+5*scale, left+5*scale, right],
            [166, 199, 199, 166, 166], lw=2.5, color=color, solid_joinstyle="miter")
    ax.plot([left, left], [202, 257], lw=.8, color=color, alpha=.5, ls=":")
ax.plot([1148, 1148, 1160], [166, 199, 199], lw=2.5, color=blue)
label(48, 287, "Each number is the gap in ticks to the next falling edge. Subtract 12 to read each four-bit value after sync.", 12, light)
ax.axhline(315, .04, .96, lw=1, color="#D2DFEB")
for y, data, color, title, report in [
        (370, clean, teal, "Original", "0x12345    CRC B passes"),
        (448, damaged, orange, "One tick later", "0x22345    CRC B fails")]:
    width = data[3] - data[2]
    x, t = 275, 24
    end = x + width * t
    label(48, y, title, 14, color, bold=True)
    ax.plot([x-36, x, x, x+5*t, x+5*t, end, end, end+52],
            [y-16, y-16, y+16, y+16, y-16, y-16, y+16, y+16],
            color=color, lw=3, solid_joinstyle="miter")
    label(702, y, f"{width} ticks", 13, color, bold=True)
    label(873, y, report, 14, color, bold=True)
ax.plot([587, 587], [389, 469], lw=1.2, ls="--", color=teal)
label(48, 501, "I lengthened the first data pulse and left the checksum untouched. The next frame decoded correctly.", 12, light)
fig.savefig(root / "docs/figures/sent.png", dpi=160)
