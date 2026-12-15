"""Audit a flat Tiny Tapeout CMOS5L clock tree independently of timing reports."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re


def audit(path: Path, dest: Path):
    revision = json.loads((path/"commit_id.json").read_text())["commit"][:7]
    text = (path/"tt_um_rohen_engine.v").read_text(encoding="utf-8")
    drivers = {}
    sinks = defaultdict(Counter)
    clocks = 0
    # The flow emits one named-port standard cell per instance. Fail closed
    # when its conventions change instead of silently dropping unknown loads.
    for cell, name, ports in re.findall(r"^ *(sg13cmos5l_\w+)\s+(\S+)\s+\((.*?)\);", text, re.S | re.M):
        pins = dict(re.findall(r"\.(\w+)\(([^()]*)\)", ports))
        if name.startswith("clkbuf_"):
            assert "_buf_" in cell and pins["X"] not in drivers, name
            drivers[pins["X"]] = (name, cell, pins["A"])
        for pin, net in pins.items():
            if pin == "CLK":
                clocks += 1
                assert net.startswith("clknet_"), (name, net)
            if pin == "X" or not net.startswith("clknet_"):
                continue
            if pin == "CLK":
                sinks[net]["register"] += 1
            elif name.startswith("clkbuf_") and pin == "A":
                sinks[net]["buffer"] += 1
            elif name.startswith("clkload") and pin == "A" and ("_inv_" in cell or "_buf_" in cell):
                sinks[net]["dummy"] += 1
            else:
                raise ValueError(f"Unexpected load {name}.{pin} on {net}")
    assert clocks and drivers.keys() == sinks.keys()
    assert clocks == len(re.findall(r"\.CLK\(", text)), "unaccounted clock port"
    assert sum(c["buffer"] for c in sinks.values()) == len(drivers)-1
    roots = [net for net, (_, _, parent) in drivers.items() if parent == "clk"]
    assert len(roots) == 1
    depths = Counter()
    with dest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["revision", "driver", "cell", "net", "buffer_stages",
                         "buffer_loads", "register_loads", "dummy_loads", "total_loads"])
        for net, (name, cell, _) in drivers.items():
            current, path_seen = net, set()
            while current != "clk":
                assert current not in path_seen, current
                path_seen.add(current)
                current = drivers[current][2]
            c = sinks[net]
            if c["register"]:
                depths[len(path_seen)] += c["register"]
            writer.writerow([revision, name, cell, net, len(path_seen), c["buffer"],
                             c["register"], c["dummy"], sum(c.values())])
    peak = max(sum(c.values()) for c in sinks.values())
    print(f"{revision}: {len(drivers)} clock buffers, {clocks} clock pins, "
          f"root loads {sum(sinks[roots[0]].values())}, peak loads {peak}")
    print("Register count by clock depth", dict(sorted(depths.items())))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path, help="unpacked tt_submission directory")
    parser.add_argument("out", type=Path, help="load table to write")
    args = parser.parse_args()
    audit(args.submission, args.out)
