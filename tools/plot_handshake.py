"""Render the four-request baseline from the archived gate and emulator traces."""
import ast
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
archive = root / "docs/verification"
gates = (archive / "e951ff3/replay.txt").read_text().split("\nretry.asm\n")[1].split("\nfast_retry.asm")[0]
edges = [int(x) for x in re.findall(r"EDGE (\d+) [01]", gates)]
capture = int(re.search(r"OBS 1 81 (\d+)", gates)[1])
pio = (archive / "d241c84/replay.txt").read_text()
record = re.search(r"retry.pio reply_on 4 select_ns (\[.*?\]) release_ns (\[.*?\])", pio)
starts, releases = map(ast.literal_eval, record.groups())
assert starts == edges[::2] == [0, 840, 1680, 2520]
assert edges[1::2] == [200, 1040, 1880, 2680]
assert releases == [280, 1120, 1960, 2680] and capture == 2640
reply = starts[-1] + 20  # Simulated peer delay in the fourth-request test.
navy, blue, violet, green = "#132C48", "#1957C7", "#773CBC", "#007856"
fig, ax = plt.subplots(figsize=(12, 6.7))
fig.subplots_adjust(0, 0, 1, 1)
ax.set(xlim=(0, 1200), ylim=(670, 0))
ax.axis("off")


def text(x, y, label, color=navy, size=13, align="left", bold=False):
    ax.text(x, y, label, color=color, fontsize=size, va="center", ha=align,
            fontweight="bold" if bold else "normal")


def x(t):
    return 223 + .317*t


text(36, 40, "Three silent requests. One successful reply.", size=22, bold=True)
text(36, 83, "25 MHz simulation   /   Time from first selection in ns   /   A low select line means the sensor is active.")
for i, start in enumerate(starts):
    left, right = x(start), x(releases[i])
    ax.fill_between([left, right], 164, 444, color="#EBF7F1" if i == 3 else "#F0F4FA")
    ax.plot([left, left], [160, 448], color="#8497AF", ls="--", lw=1)
    text(left, 133, f"{i+1}   " + ("REPLY" if i == 3 else "MISS"), green if i == 3 else navy, 13, bold=True)
    text(left, 470, f"{start:,}", align="center")

for y, name, color, ends in [(185, "ASIC select", blue, edges[1::2]),
                             (275, "PIO select", violet, releases),
                             (365, "Sensor reply", green, None)]:
    text(35, y+21, name, color, 15, bold=True)
    text(195, y, "1", size=11)
    text(195, y+42, "0", size=11)
    points = [(-25, 0)]
    if ends:
        for start, end in zip(starts, ends):
            points.extend([(start, 0), (start, 42), (end, 42), (end, 0)])
    else:
        points = [(-25, 42), (reply, 42), (reply, 0), (2680, 0), (2680, 42)]
    points.append((2890, points[-1][1]))
    ax.plot([x(t) for t, _ in points], [y+h for _, h in points], color=color, lw=3, solid_joinstyle="miter")
    if ends:
        text(x(ends[0])+13, y+34, f"{ends[0]} ns", color, 12, bold=True)

ax.plot([36,1164], [504,504], color="#C7D3E2")
text(36, 538, "REQUEST 4   /   EVENT TIMES", size=12, bold=True)
for i, (t, event, color) in enumerate([(starts[-1], "Both select", navy), (reply, "Sensor answers", green),
                                       (capture, "ASIC records match", blue), (releases[-1], "Both release", navy)]):
    left = 36 + i*291
    text(left, 581, f"{t:,} ns", color, 18, bold=True)
    text(left, 622, event, size=14)
fig.savefig(root / "docs/figures/fourth-reply.png", dpi=160)
