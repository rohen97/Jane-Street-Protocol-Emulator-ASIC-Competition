"""Draw the measured SPI launch, trigger and decoded reply bits."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
INK, GREY = "#102D4B", "#49627B"
A, B, BLUE, ERR = "#00745D", "#7743A1", "#1957BC", "#AE3706"


def render():
    rows = {}
    for line in (ROOT / "docs/verification/v2/trigger.txt").read_text().splitlines():
        _, cmd, word, launch, pulse, width = line.split()
        rows.setdefault(cmd, []).append((int(word, 16), int(launch), int(pulse), int(width)))
    good, fault = rows["25"][0], rows["a5"][0]
    word, start, pulse, width = fault
    assert rows["a5"] == [fault]*3 and start == pulse == 10 and width == 4
    assert good == (word ^ 1, start, -1, 0)
    fig = plt.figure(figsize=(13, 8))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1300), ylim=(800, 0))
    ax.axis("off")

    def text(x, y, s, size=13, color=INK, bold=False, align="left"):
        ax.text(x, y, s, ha=align, va="center", fontsize=size, color=color,
                weight="bold" if bold else "normal", family="DejaVu Sans")

    def x(t):
        return 300 + (t-6)*93

    text(40, 39, "One clock edge starts the faulty reply and the trigger", 22, INK, True)
    text(40, 83, "Command 0xA5 tells A to send bad parity. A signals B, and both log the event two clocks before launch.")
    ax.add_patch(Rectangle((x(start), 155), 93*width, 268, color="#F5EFFB"))
    for t in range(6, 17):
        ax.plot([x(t)]*2, [154, 425], lw=1, color="#D2DEE9")
        text(x(t), 135, str(t), 12, BLUE if t in (8,10,14) else GREY, True, "center")
    text(40, 135, "Chip clock offset", 13, GREY, True)
    text(40, 197, "50 MHz clock", 14, INK, True)
    text(40, 224, "20 ns per cycle", 12, GREY)
    for t in range(6, 16):
        ax.plot([x(t),x(t),x(t+.5),x(t+.5),x(t+1)], [220,183,183,220,220], color=INK, lw=2)
    for name, label, y, color, left, right in [
            ("A   Reply enabled", "MISO output enable", 315, A, start, None),
            ("B   Analyser trigger", "UIO4 pulse", 410, B, pulse, pulse+width)]:
        text(40, y-29, name, 14, color, True)
        text(40, y-2, label, 12, GREY)
        points = [(6,y),(left,y),(left,y-46),(right or 16,y-46)]
        if right:
            points.extend([(right,y),(16,y)])
        ax.plot([x(t) for t,_ in points],[v for _,v in points],lw=3,color=color)
        ax.scatter([x(left)], [y-46],s=68,color=color,zorder=6)
    ax.plot([x(start)]*2, [154,438], ls="--", color=BLUE, lw=2)
    ax.plot([x(8)]*2, [154,438], ls=":", color=GREY, lw=1.7)
    text(x(8), 459, "Both log", 12, GREY, True, "center")
    text(x(10), 459, "Both start", 13, BLUE, True, "center")
    text(x(14), 459, "B releases", 12, B, True, "center")
    text(x(12), 390, f"{width*20} ns", 14, B, True, "center")
    text(x(14)+18, 293, "A continues", 12, A, True)
    ax.plot([40,1260],[494,494],color="#CCD8E4",lw=1.6)
    text(40, 532, "What the analyser would capture", 18, INK, True)
    text(1260, 532, "1 MHz SPI   /   16 bits, most significant first", 13, GREY, False, "right")
    for i in range(16):
        xx = 296 + i*59
        last = i == 15
        text(xx+27, 578, "Parity" if last else str(15-i), 11, ERR if last else GREY, True, "center")
        for y, value in [(622,good[0]),(684,word)]:
            ax.add_patch(Rectangle((xx,y-26),54,52,color="#FFE8D9" if last else "#E8F5F1"))
            text(xx+27,y,str((value >> (15-i)) & 1),16,ERR if last else A,True,"center")
    text(40,622,f"Normal   0x{good[0]:04X}",14,A,True)
    text(40,684,f"Fault       0x{word:04X}",14,ERR,True)
    text(40,753,"I trigger on the first bit so the analyser can record the whole reply. Only the final bit changes.",14,INK,True)
    fig.savefig(ROOT / "docs/figures/v2-trigger.png", dpi=125)
    plt.close(fig)


if __name__ == "__main__":
    render()
