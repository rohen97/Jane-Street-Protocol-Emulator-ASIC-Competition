"""Draw the firmware map and the measured two-dimensional boundary as SVG."""

from pathlib import Path
import csv
from html import escape

root = Path(__file__).parent / "results"
navy = "#0b1421"
muted = "#bfd0e4"
green = "#64e2bc"
blue = "#8dbfff"
gold = "#ffc775"
red = "#ff988c"


def begin(h, title):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {h}" role="img"><title>{title}</title><rect width="100%" height="100%" rx="16" fill="{navy}"/>'
    ]


def text(x, y, s, size=19, colour=muted, weight=400):
    svg.append(
        f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" fill="{colour}" font-weight="{weight}">{escape(s)}</text>'
    )


def box(x, y, w, h, c, r=9):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')


def panel(x, y, w, title, c, lines):
    box(x, y, w, 146, "#152840")
    box(x, y, 5, 146, c, 2)
    text(x + 20, y + 34, title, 22, c, 700)
    for i, s in enumerate(lines):
        text(x + 20, y + 69 + i * 28, s, 18)


def arrow(x, y, u, v, c):
    svg.append(f'<path d="M{x} {y} L{u} {v}" stroke="{c}" stroke-width="3"/>')
    if y == v:
        d = 1 if u > x else -1
        svg.append(f'<path d="M{u} {v}l{-10 * d} -6v12Z" fill="{c}"/>')
    else:
        svg.append(f'<path d="M{u} {v}l-6 -10h12Z" fill="{c}"/>')


def save(name):
    (root / name).write_bytes(("\n".join(svg) + "\n</svg>\n").encode())


svg = begin(568, "V5.2 SPI sensor and trigger")
text(36, 48, "One start, two independent programs", 33, "white", 700)
text(
    36,
    83,
    "I load the two engines once. They share a 50 MHz clock and a timestamp counter.",
    21,
)
panel(
    36,
    122,
    270,
    "1   Controller",
    blue,
    [
        "Select, clock and data",
        "arrive on A0, A1 and A2.",
        "The first clock starts work.",
    ],
)
panel(
    370,
    122,
    362,
    "2   Engine A  /  32 words",
    green,
    [
        "Read a command. Choose a reply.",
        "On deselection, release the wire",
        "and discard an unfinished reply.",
    ],
)
panel(
    796,
    122,
    288,
    "3   Reply on A3",
    blue,
    ["25  →  5560   normal", "A5  →  5561   fault", "Other  →  FFFF   error"],
)
arrow(306, 195, 370, 195, blue)
arrow(732, 195, 796, 195, blue)
panel(
    36,
    354,
    330,
    "A’s rolling event log",
    red,
    [
        "Keep nine events before the first",
        "fault or cut, then six more.",
        "Recording stops. Execution runs.",
    ],
)
panel(
    430,
    354,
    302,
    "Engine B  /  7 words",
    gold,
    [
        "Listen for the fault signal.",
        "Drive B0 high for four ticks.",
        "Return to listening.",
    ],
)
panel(
    796,
    354,
    288,
    "External analyser",
    gold,
    [
        "Use the 80 ns pulse as a",
        "marker. Check the reply",
        "and the next transaction.",
    ],
)
arrow(427, 268, 427, 313, red)
arrow(427, 313, 202, 313, red)
arrow(202, 313, 202, 354, red)
text(211, 303, "Events", 17, red)
arrow(579, 268, 579, 354, gold)
text(590, 314, "A5 signal", 17, gold)
arrow(732, 427, 796, 427, gold)
text(
    36,
    540,
    "The computer reads the 16 saved events after the run. The external test controller records the complete run.",
    18,
)
save("architecture.svg")

rows = list(csv.DictReader((root / "boundary.csv").open()))
svg = begin(790, "Speed and gap combinations where all 30 cases pass")
text(32, 47, "Where I would use each design", 33, "white", 700)
text(
    32,
    82,
    "V5.2 at 50 MHz versus two PIO state machines at 125 MHz. Each cell requires 30 clean trials out of 30.",
    20,
)
for i, (c, label) in enumerate(
    [
        (green, "Both pass"),
        (blue, "V5.2 only"),
        (gold, "PIO only"),
        (red, "Neither passes all"),
    ]
):
    box(35 + i * 254, 109, 19, 19, c, 4)
    text(65 + i * 254, 126, label, 19)
text(35, 172, "SPI MHz", 18)
for j, r in enumerate(rows[:9]):
    text(156 + 105 * j, 172, r["gap_ns"] + " ns", 17)
for i, r in enumerate(rows):
    x, y = i % 9, i // 9
    if x == 0:
        text(42, 202 + y * 24, f"{500 / int(r['half_ns']):.2f}", 17)
    a, p = int(r["asic"]) == 30, int(r["pair125"]) == 30
    box(
        138 + x * 105,
        185 + y * 24,
        100,
        20,
        green if a and p else blue if a else gold if p else red,
        3,
    )
text(
    35,
    766,
    "Columns show time between requests. Each row changes the serial clock. These are simulated operating points.",
    18,
)
save("boundary.svg")
