"""Render the architecture comparison from the two archived fourth replies."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from plot_v2 import readings

ROOT = Path(__file__).resolve().parents[1]
INK, GREY = "#102D4B", "#49627B"
BLUE, GREEN, PURPLE, RUST = "#1957BC", "#00745D", "#7743A1", "#AE3706"


def render():
    events = readings()
    words = (0x5560, 0x5561)
    for word in words:
        log = events[word][1]
        assert [t for t, _, _ in log] == [38, 77, 116, 155, 1783]
        assert log[-1][2] == word

    fig = plt.figure(figsize=(13, 7.6))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1300), ylim=(760, 0))
    ax.axis("off")

    def label(x, y, text, size=13, color=INK, bold=False):
        ax.text(x, y, text, ha="center", va="center", fontsize=size, color=color,
                weight="bold" if bold else "normal", family="DejaVu Sans")

    def box(x, y, w, h, edge, fill, dashed=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=13",
                                    facecolor=fill, edgecolor=edge, linewidth=1.6,
                                    linestyle="--" if dashed else "-"))

    def arrow(x, y, end, color):
        ax.add_patch(FancyArrowPatch((x, y), (end, y), arrowstyle="-|>",
                                     mutation_scale=17, linewidth=2, color=color))

    label(650, 40, "Why I gave the sensor its own engine", 23, bold=True)
    label(650, 83, "I wanted to change the fourth reply while keeping the controller’s timing fixed.", 15, GREY)
    ax.plot([650, 650], [125, 717], lw=1.3, color="#CCD8E4")
    for x, dual in [(25, False), (675, True)]:
        center = x + 300
        label(center, 144, "V2    Two engines" if dual else "V1    One engine", 19, INK, True)
        label(center, 184, "Two programs run together" if dual else "One program runs at a time", 14, GREY)
        # The dashed peer on the left sits outside the V1 chip.
        box(x, 216, 600 if dual else 270, 277, "#BACBDB", "#F5F8FC")
        label(center if dual else x + 135, 246, "On chip   ·   Shared 16-bit clock counter" if dual else "On chip", 13, BLUE, True)
        for pos, sensor in [(x+17, False), (x+347, True)]:
            external = sensor and not dual
            color = GREY if external else PURPLE if sensor else GREEN
            fill = "#FFFFFF" if external else "#F5EFFB" if sensor else "#E7F6F1"
            box(pos, 279, 236, 145, color, fill, external)
            title = ("Engine B" if dual else "External device") if sensor else ("Engine A" if dual else "Single engine")
            label(pos+118, 309, title, 15, color, True)
            label(pos+118, 350, "Sensor" if sensor else "Controller", 14, INK, True)
            action = ("I choose its reply" if dual else "Supplies the reply") if sensor else "Asks and waits"
            label(pos+118, 391, action, 12.5, color)
        label(center, 309, "Ask", 12, GREEN, True)
        arrow(x+256, 330, x+344, GREEN)
        label(center, 363, "Reply", 12, PURPLE if dual else GREY, True)
        arrow(x+344, 387, x+256, PURPLE if dual else GREY)
        if dual:
            label(center, 458, "Four pins and 16 event records per engine", 13, BLUE, True)
        else:
            label(x+135, 458, "Latest 8-bit time", 13, BLUE, True)
            label(x+465, 458, "Outside the chip", 12, GREY)
        label(center, 527, "What I can recover from the test", 14, GREY, True)
        box(x+3, 557, 594, 147, "#D7E1EA", "#FAFBFE")
        if dual:
            label(center, 587, "Same timing, different final bit", 15, INK, True)
            for word, y in zip(words, (631, 673)):
                bad = word.bit_count() % 2
                label(x+167, y, f"0x{word:04X}", 16, INK, True)
                label(x+393, y, "Parity error" if bad else "Parity valid", 15,
                      RUST if bad else GREEN, True)
        else:
            label(center, 587, "Same timing, same verdict", 15, INK, True)
            label(center, 631, "Both replies pass the timing check.", 14)
            label(center, 673, "The probe never reads the final bit.", 13, RUST, True)

    label(650, 735, "In the V2 simulation I connected the two pin groups externally. Host software checked parity.", 13, GREY)
    fig.savefig(ROOT / "docs/figures/v1-v2-architecture.png", dpi=125, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    render()
