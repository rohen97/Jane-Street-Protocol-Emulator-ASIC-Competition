"""Build functional models for just the cell types in the routed netlist.

Yosys reads the pinned IHP Liberty functions, including the flip-flop equation
and asynchronous clear. The physical netlist itself is never re-synthesised.
"""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

from cells import CORNERS


def build(netlist, lib, out):
    data = lib.read_bytes()
    if sha256(data).hexdigest() != CORNERS["typ_1p20V_25C"]:
        raise ValueError("Wrong IHP library")
    instances = re.findall(r"^\s*(sg13cmos5l_\w+)\s+\S+\s+\(([^;]*?)\);", netlist.read_text(), re.M)
    types = {name for name, _ in instances}
    if not types or not any(".RESET_B(" in body for _, body in instances):
        raise ValueError("Missing routed logic")
    # The four filler and decoupling types are pinless in this netlist.
    empty = {name for name, body in instances if not body.strip()}
    for name, body in instances:
        if name in empty and (body.strip() or not re.fullmatch(r"sg13cmos5l_(fill|decap)_\d+", name)):
            raise ValueError(f"Unexpected empty instance of {name}")
    raw = data.decode("utf8")
    blocks = re.findall(r"^  cell \((\w+)\) \{.*?^  \}", raw, re.M | re.S)
    if types - set(blocks):
        raise ValueError(f"Missing cells {types - set(blocks)}")
    keep = types - empty
    with (out / "used.lib").open("w") as f:
        print("library (routed) {", file=f)
        for name in sorted(keep):
            start = raw.index(f"  cell ({name}) {{")
            end = raw.index("\n  }", start) + 4
            print(raw[start:end], file=f)
        print("}", file=f)
    subprocess.run(["yosys", "-q", "-p", "read_liberty used.lib; write_verilog -noattr cells.v"],
                   check=True, cwd=out)
    generated = out / "cells.v"
    modules = set(re.findall(r"^module\s+(\w+)", generated.read_text(), re.M))
    if modules != keep:
        raise ValueError(f"Unexpected set of generated cells {modules ^ keep}")
    with generated.open("a") as f:
        for name in sorted(empty):
            print(f"module {name} (); endmodule", file=f)
    print(f"Loaded {len(keep)} functional types and {len(empty)} physical-only types", flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
