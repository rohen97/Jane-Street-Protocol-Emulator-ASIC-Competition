"""Generate an unpowered KiCad breakout. All positions in millimetres."""

from pathlib import Path
from uuid import uuid5, NAMESPACE_URL


def uid(key):
    return str(uuid5(NAMESPACE_URL, "asic/v4/bench/" + key))


nets = ["CS_N", "SCLK", "MOSI", "MISO", "TRIGGER", "GND"]
parts = [
    """(kicad_pcb (version 20240108) (generator "v4_fixture")
  (general (thickness 1.6))
  (paper "A4")
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal)
     (36 "B.SilkS" user "b.silkscreen") (37 "F.SilkS" user "f.silkscreen")
     (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user))
  (setup (pad_to_mask_clearance 0))
  (net 0 "")"""
]
for n, name in enumerate(nets, 1):
    parts.append(f'  (net {n} "{name}")')


def label(x, y, s):
    parts.append(
        f'  (gr_text "{s}" (at {x} {y}) (layer "F.SilkS") (uuid "{uid(s)}") (effects (font (size 1 1) (thickness 0.15))))'
    )


def header(ref, x, y, n):
    parts.append(f'''  (footprint "V4:Header_1x{n}" (layer "F.Cu") (uuid "{uid(ref)}") (at {x} {y})
    (property "Reference" "{ref}" (at 0 -2.5) (layer "F.SilkS") (uuid "{uid(ref + "r")}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "2.54mm" (at 0 0) (layer "F.SilkS") (hide yes) (uuid "{uid(ref + "v")}") (effects (font (size 1 1) (thickness 0.15))))
    (attr through_hole)''')
    for i in range(n):
        shape = "rect" if not i else "circle"
        parts.append(
            f'    (pad "{i + 1}" thru_hole {shape} (at 0 {2.54 * i:.2f}) (size 1.75 1.75) (drill 1) (layers "*.Cu" "*.Mask") (net {i + 1} "{nets[i]}") (uuid "{uid(ref + str(i))}"))'
        )
    parts.append("  )")


def route(n, x, y, xx, yy):
    parts.append(
        f'  (segment (start {x} {y}) (end {xx} {yy}) (width 0.35) (layer "F.Cu") (net {n}) (uuid "{uid(str((n, x, y, xx, yy)))}"))'
    )


for j, x in enumerate([106, 128, 150], 1):
    header("J" + str(j), x, 88, 6)
    label(x, 82, ["HOST", "DUT", "PROBE"][j - 1])
header("J4", 138, 88, 1)
label(138, 82, "B1")
for i, name in enumerate(nets):
    y = round(88 + i * 2.54, 2)
    label(116, y, name)
    for x, xx in (
        [(106, 128), (128, 138), (138, 150)] if not i else [(106, 128), (128, 150)]
    ):
        route(i + 1, x, y, xx, y)
label(128, 104, "V4    /    PASSIVE    /    NO POWER")
parts.append(
    f'  (gr_rect (start 101 80) (end 155 106) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{uid("outline")}"))'
)
parts.append(")")
Path(__file__).with_name("fixture.kicad_pcb").write_bytes(
    ("\n".join(parts) + "\n").encode()
)
