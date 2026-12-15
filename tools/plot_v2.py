"""Plot the measured fourth-reply cases from test/v2_paired.py."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "docs/verification/v2/paired.txt"
INK, LIGHT = "#102D4B", "#49627B"
BLUE, GREEN, RED = "#1957BC", "#00745D", "#AE3706"


def readings():
    """Find by the actual controller log, independent of test ordering."""
    by_word = {}
    for part in TRACE.read_text(encoding="ascii").split("CASE ")[1:]:
        head, *rows = part.splitlines()
        if not head.endswith(" ssi"):
            continue
        pins, events = [], []
        for row in rows:
            fields = row.split()
            if fields[0] == "P":
                pins.append((int(fields[1]), int(fields[3], 16)))
            if fields[:2] == ["E", "0"]:
                events.append((int(fields[2]), int(fields[3], 16), int(fields[4], 16)))
        if [tag for _, tag, _ in events] == [255, 255, 255, 1, 2]:
            by_word[events[-1][2]] = (pins, events)
    return by_word


def level(pins, tick, bit):
    value = next(value for t, value in reversed(pins) if t <= tick)
    return (value >> bit) & 1


def render():
    data = readings()
    valid, events = data[0x5560]
    corrupt, other = data[0x5561]
    assert [t for t, _, _ in events] == [t for t, _, _ in other]
    assert [(t, tag) for t, tag, _ in events[:4]] == [(38, 255), (77, 255), (116, 255), (155, 1)]
    fig, ax = plt.subplots(figsize=(12.8, 7.5))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 1280), ylim=(750, 0))
    ax.axis("off")

    def label(x, y, value, size=13, color=INK, bold=False, align="left"):
        ax.text(x, y, value, fontsize=size, color=color, ha=align, va="center",
                fontweight="bold" if bold else "normal")

    def steps(pins, bit, start, end, y, height, color):
        xs, ys = [], []
        for t in [start, *(t for t, _ in pins if start < t < end), end]:
            xs.append(x(t))
            ys.append(y + height * (1 - level(pins, t, bit)))
        ax.step(xs, ys, where="post", color=color, lw=2.5, solid_capstyle="butt")

    label(38, 38, "Both replies arrive on request four. Only one reading passes.", 20, bold=True)
    label(40, 81, "Two simulations at 50 MHz   /   One program requests the angle and the other emulates the sensor.", 13, LIGHT)

    # Every shaded miss starts when the select pin falls.
    starts = [t for t, v in valid if t and not v & 1 and level(valid, t-1, 0)]
    assert starts == [30, 69, 108, 147]
    assert [r for r in valid if r[0] <= 174] == [r for r in corrupt if r[0] <= 174]
    x = lambda t: 211 + (t-14) * 1025 / 160
    for idx, (start, (t, tag, _)) in enumerate(zip(starts, events)):
        color = GREEN if tag == 1 else RED
        ax.axvspan(x(start), x(t), .635, .8, color=color, alpha=.08, lw=0)
        label(x(start), 131, f"Request {idx+1}", 12, bold=True, align="center")
        ax.scatter(x(t), 199, s=62, color=color, zorder=4)
        label(x(t), 227, "Reply" if tag == 1 else "Timeout", 12, color, True, "center")
    label(40, 180, "Select", 14, BLUE, True)
    label(40, 266, "Sensor data", 14, GREEN, True)
    steps(valid, 0, 14, 174, 163, 36, BLUE)
    steps(valid, 3, 14, 174, 251, 32, GREEN)
    label(211, 313, "Each missed request costs 780 ns. The fourth selection starts 2.34 µs after the first.", 12, LIGHT)
    ax.axhline(340, .03, .97, color="#CEDAE9")

    # The target clears the presence signal on the first falling edge,
    # then shifts data out after each rising edge.
    first = next(t for t, p in valid if t > starts[-1] and not p & 2)
    end = first + 1600
    x = lambda t: 211 + (t - first) * 1025 / 1600
    label(39, 377, "Inside the fourth request", 16, bold=True)
    label(397, 377, "16 bits at 500 kHz   /   32 µs", 12, LIGHT)
    fields = [f"D{i}" for i in range(9, -1, -1)] + ["OCF", "COF", "LIN", "INC", "DEC", "PAR"]
    for i, name in enumerate(fields):
        left = first + 100*i
        color = BLUE if i < 10 else GREEN if i < 15 else RED
        ax.fill_between([x(left)+1, x(left+100)-1], 411, 661, color=color,
                        alpha=.06 if i < 15 else .16, lw=0)
        label(x(left+50), 433, name, 11, color, True, "center")
    label(40, 479, "Clock", 14, BLUE, True)
    steps(valid, 1, first, end, 463, 32, BLUE)
    for pins, word, y, caption, color in [
            (valid, 0x5560, 529, "Valid", GREEN),
            (corrupt, 0x5561, 607, "Parity error", RED)]:
        label(40, y, caption, 13, color, True)
        label(40, y+26, f"0x{word:04X}", 12, LIGHT)
        steps(pins, 3, first, end, y, 32, color)
        for i in range(16):
            sample = first + i*100 + 80
            bit = level(pins, sample, 3)
            assert bit == (word >> (15-i)) & 1
            label(x(sample), y+16, str(bit), 10, color, True, "center")
    label(40, 703, "Both words encode angle 341. The host rejects the second because its parity bit is wrong.", 14, bold=True)
    fig.savefig(ROOT / "docs/figures/v2-fourth.png", dpi=150)


if __name__ == "__main__":
    render()
