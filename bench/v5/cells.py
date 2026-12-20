"""Extract the RESET_B constraints of the actual routed permission registers.

This is a cell-level library lookup. It does not model the path from the pad
or guarantee an external pulse width. The reference PDK revision and hashes
are pinned independently of the netlist.
"""

import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

CORNERS = {
    "fast_1p32V_m40C": "af12d75a72d19648fa690027d29843fbae550aa91f4e40dd3339c7116d6e425d",
    "typ_1p20V_25C": "34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad",
    "slow_1p08V_125C": "3ee222c580ba33acb2131ac2bf224ff8ee9700751835b73aaec72b670bb31d3c",
}


def mapped_cells(netlist):
    cells = {}
    for name, body in re.findall(r"^\s*(sg13cmos5l_\w+)\s+([^;]+);", netlist, re.M):
        grant = re.search(r"\.Q\(\s*\\ports\[(\d+)\]\.machine\.grant\[(\d+)\]\s*\)", body)
        if grant:
            key = tuple(map(int, grant.groups()))
            if key in cells or ".RESET_B(" not in body:
                raise ValueError(f"Unexpected permission cell at {key}")
            cells[key] = name
    return cells


def numbers(text):
    return list(map(float, re.findall(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", text)))


def arc(reset, what):
    body = reset.split(f"timing_type : {what};", 1)[1].split("values (", 1)
    slews = numbers(body[0].split("index_1 (", 1)[1].split(");", 1)[0])
    values = numbers(body[1].split(");", 1)[0])
    return slews, values


def rows(libdir, cells):
    for corner, digest in CORNERS.items():
        lib = libdir / f"sg13cmos5l_stdcell_{corner}.lib"
        data = lib.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected contents of {lib.name}")
        text = data.decode("utf8")
        if 'time_unit : "1ns";' not in text:
            raise ValueError("Check time units")
        for cell in sorted(set(cells.values())):
            block = text.split(f"  cell ({cell}) {{", 1)[1].split("\n  cell (", 1)[0]
            reset = block.split("pin (RESET_B)", 1)[1].split("\n    pin (", 1)[0]
            slews, widths = arc(reset, "min_pulse_width")
            # These extrema range over all tabulated clock and reset slews.
            recovery = max(arc(reset, "recovery_rising")[1])
            removal = max(arc(reset, "removal_rising")[1])
            count = list(cells.values()).count(cell)
            for slew, width in zip(slews, widths, strict=True):
                yield corner, cell, count, slew, width, recovery, removal


if __name__ == "__main__":
    netlist, libdir = map(Path, sys.argv[1:])
    cells = mapped_cells(netlist.read_text())
    if set(cells) != {(lane, bit) for lane in (0, 1) for bit in range(4)}:
        raise ValueError(f"Expected four permission registers per lane, found {cells}")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["corner", "cell", "count", "reset_fall_ns", "min_low_ns",
                     "max_recovery_over_table_ns", "max_removal_over_table_ns"])
    writer.writerows(rows(libdir, cells))
