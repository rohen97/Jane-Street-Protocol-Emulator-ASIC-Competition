"""Draw the README block diagram from the interface in src/project.v."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(12, 6.3))
fig.subplots_adjust(0, 0, 1, 1)
ax.set(xlim=(0, 1200), ylim=(630, 0))
ax.axis("off")
ink, blue, green, orange, purple = "#142943", "#2151B4", "#006C52", "#AC410B", "#6840AB"


def label(x, y, words, size=13, color=ink, bold=False):
    ax.text(x, y, words, color=color, fontsize=size, va="center",
            fontweight="bold" if bold else "normal")


def box(x, y, w, h, fill, stroke):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=14",
                                fc=fill, ec=stroke, lw=1.3))


def arrow(points, color):
    ax.plot(*zip(*points[:-1]), lw=2.3, color=color)
    ax.annotate("", xy=points[-1], xytext=points[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=2.3,
                                shrinkA=0, shrinkB=1, mutation_scale=16))


label(36, 43, "How a program becomes a signal", 23, bold=True)
for x, name in [(36, "INPUTS"), (430, "CLOCKED LOGIC"), (868, "OUTPUTS")]:
    label(x, 100, name, 12, "#526782", True)

for x, y, color, fill, title, lines in [
    (36, 135, blue, "#EFF5FF", "Host loads a program",
     ["ui_in selects the address", "uio_in carries one byte", "16 bytes of program RAM"]),
    (36, 330, orange, "#FFF3E9", "Sensor replies",
     ["uio_in[0] carries the level", "Two registers sample it", "in sequence on the clock"]),
    (868, 135, green, "#E7F7F1", "Drive the device",
     ["uo_out[0] holds the level", "Use it for UART data", "or sensor selection"]),
    (868, 330, purple, "#F5F0FF", "Read the result",
     ["uo_out[3:1] shows status", "uo_out[7:4] returns the", "timestamp in two halves"]),
]:
    box(x, y, 296, 166, fill, color)
    label(x+18, y+32, title, 15, color, True)
    for i, line in enumerate(lines):
        label(x+18, y+72+31*i, line)

box(430, 135, 340, 361, ink, ink)
label(452, 172, "Instruction sequencer", 17, "white", True)
for i, (title, detail) in enumerate([
    ("Fetch the current byte", "2 action bits + 6 count bits"),
    ("Drive, wait or halt", "Count up to 64 clocks"),
    ("Decide on each wait", "Save the time on a match"),
]):
    y = 230 + i*92
    label(452, y, title, 14, "#B9D9FF", True)
    label(452, y+31, detail, 13, "white")
label(452, 473, "or at the timeout deadline", 13, "white")
for y, left, right in [(218, blue, green), (413, orange, purple)]:
    arrow([(332,y),(429,y)], left)
    arrow([(770,y),(867,y)], right)
arrow([(600,496),(600,535),(470,535),(470,496)], orange)
label(621, 535, "Retry on timeout", 14, orange, True)
label(36, 593, "In retry mode, a miss releases the pin high and restarts at byte 0. In halt mode, the pin keeps its level.", 14)
fig.savefig(Path(__file__).resolve().parents[1] / "docs/figures/architecture.png", dpi=160)
