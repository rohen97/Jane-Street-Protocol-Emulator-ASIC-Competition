"""Audit the eight AUTO grant clear paths at the flow's actual input delay.

Usage: python3 bench/v5/async_paths.py routed.v GDS_logs.zip > async-paths.csv
OpenROAD's recovery/removal reports check a constrained clock relationship.
An asynchronous board stimulus can arrive at another time.
"""
import csv
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from cells import CORNERS


def endpoints(netlist):
    result = {}
    for cell, instance, pins in re.findall(r"^\s*(sg13cmos5l_\w+)\s+(\S+)\s+\(([^;]+);", netlist, re.M):
        m = re.search(r"\.Q\(\s*\\ports\[(\d+)\]\.machine\.grant\[(\d+)\]\s*\)", pins)
        if m and ".RESET_B(" in pins:
            result[instance] = (cell, *map(int, m.groups()))
    if {(a, b) for _, a, b in result.values()} != {(a, b) for a in range(2) for b in range(4)}:
        raise ValueError("The expected permission bits were not all found")
    return result


def extract(netlist, logs):
    cells = endpoints(netlist)
    with ZipFile(logs) as z:
        for corner in CORNERS:
            sdc, = [p for p in z.namelist() if p.endswith(f"-openroad-stapostpnr/nom_{corner}/resolved.sdc")]
            directory = sdc.removesuffix("resolved.sdc")
            constraints = z.read(sdc).decode()
            period = float(re.search(r"create_clock -name clk -period ([\d.]+)", constraints)[1])
            for report, check in [("max", "recovery"), ("min", "removal")]:
                matched = set()
                text = z.read(directory + report + ".rpt").decode()
                for path in text.split("Startpoint: ")[1:]:
                    match = re.match(r"(\S+) .*?\nEndpoint: (\S+) \((\w+) check", path)
                    if not match or match[2] not in cells or match[3] != check:
                        continue
                    pin, instance = match[1], match[2]
                    cell, lane, bit = cells[instance]
                    if pin != f"uio_in[{4*lane}]" or instance in matched:
                        raise ValueError(f"Wrong select input or duplicate check for {instance}")
                    delay, = [float(line.split()[1]) for line in constraints.splitlines()
                              if line.startswith("set_input_delay ") and "{"+pin+"}" in line]
                    slack, = re.findall(r"(-?[\d.]+)\s+slack \(MET\)", path)
                    if f"{instance}/RESET_B ({cell})" not in path or float(slack) < 0:
                        raise ValueError(f"Check the clear endpoint for {instance}")
                    matched.add(instance)
                    yield corner, lane, bit, instance, pin, period, delay, check, slack
                if matched != set(cells):
                    raise ValueError(f"Missing {check} results at {corner}")


if __name__ == "__main__":
    netlist, logs = map(Path, sys.argv[1:])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["corner", "lane", "grant_bit", "instance", "input", "period_ns",
                     "input_delay_ns", "check", "slack_ns"])
    writer.writerows(extract(netlist.read_text(), logs))
