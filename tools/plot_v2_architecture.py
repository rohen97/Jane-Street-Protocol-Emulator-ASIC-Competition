"""Draw the two host buses, independent pin groups and internal notifications."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


OUTPUT = Path(__file__).resolve().parents[1] / "docs/figures/v2-architecture.png"
INK, MUTED = "#102D4B", "#49627B"
HOST, A, B, EVENT = "#1957BC", "#00745D", "#7743A1", "#AB470B"


def render():
    fig, ax = plt.subplots(figsize=(13.6, 7.1))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 1360), ylim=(710, 0))
    ax.axis("off")

    def txt(x, y, value, size=12, color=INK, weight="normal", align="left"):
        ax.text(x, y, value, ha=align, va="center", fontsize=size,
                fontweight=weight, color=color, family="DejaVu Sans")

    def box(x, y, w, h, color, fill="white", radius=14, width=1.6):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                    edgecolor=color, facecolor=fill, linewidth=width))

    def line(x, y, xx, yy, color, both=False):
        ax.add_patch(FancyArrowPatch((x, y), (xx, yy), mutation_scale=15, linewidth=2,
                                     arrowstyle="<|-|>" if both else "-|>", color=color))

    txt(44, 41, "Two programs, one clock", 23, INK, "bold")
    txt(44, 84, "I load both programs from the host. Once they start, the wires decide what happens next.", 14, MUTED)
    box(318, 125, 716, 471, "#CBD8E6", "#F6F9FC", 22)
    txt(346, 156, "ON CHIP", 11, MUTED, "bold")
    txt(1000, 156, "Shared 16-bit timestamp", 12, INK, "bold", "right")
    box(42, 200, 181, 320, HOST, "#F1F6FF")
    txt(64, 239, "Host", 17, HOST, "bold")
    for y, value in [(291, "Load A and B"), (319, "Start together"), (414, "Read records"), (442, "Check results")]:
        txt(64, y, value, 11.5)
    line(223, 269, 350, 269, HOST)
    txt(284, 243, "UI [7:0]", 11, HOST, "bold", "center")
    line(350, 459, 223, 459, HOST)
    txt(284, 434, "UO [7:0]", 11, HOST, "bold", "center")
    box(350, 187, 145, 371, HOST)
    for y, value in [(243, "Load"), (272, "and start"), (443, "Select"), (472, "and read")]:
        txt(422, y, value, 12, HOST, "bold", "center")
    ax.plot([368, 477], [363, 363], color="#CBD8E6", lw=1.5)

    for y, name, pins, color, fill, example in [
        (187, "A", "3:0", A, "#E7F6F1", "SPI sensor"),
        (408, "B", "7:4", B, "#F4EEFC", "Trigger pulse"),
    ]:
        box(575, y, 425, 150, color, fill)
        txt(600, y + 29, "Engine " + name, 15, color, "bold")
        txt(600, y + 64, "32 instructions   ·   16 event records", 12)
        txt(600, y + 95, "Wait, sample, decide and drive", 12)
        txt(600, y + 125, "Two input registers per wire", 11, MUTED)
        line(495, y + 75, 575, y + 75, HOST, True)
        line(1000, y + 75, 1133, y + 75, color, True)
        box(1133, y, 185, 150, color)
        txt(1225, y + 39, f"UIO [{pins}]", 14, color, "bold", "center")
        txt(1225, y + 76, "Four pins", 12, INK, "normal", "center")
        txt(1225, y + 111, example, 11.5, color, "normal", "center")
    line(617, 337, 617, 408, EVENT, True)
    txt(643, 371, "One pending signal each way", 12.5, EVENT, "bold")
    txt(44, 641, "Example", 13, INK, "bold")
    txt(155, 641, "A recognises the fault command and signals B. Both record the same clock tick.", 13, INK)
    txt(155, 676, "Two clocks later A starts the reply and B raises the trigger. No host command is needed.", 13, INK)
    fig.savefig(OUTPUT, dpi=145, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    render()
