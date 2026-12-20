"""Scratch-only logic variants and ABC mapping. No modification to the submitted chip."""

from pathlib import Path
import csv
import json
from functools import lru_cache
import hashlib
import re
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
LIB = "https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_slow_1p08V_125C.lib"
HASH = "3ee222c580ba33acb2131ac2bf224ff8ee9700751835b73aaec72b670bb31d3c"
NEW = "(sample & mask) == (levels & mask)"
OLD = "((sample ^ levels) & mask) == 0"
TOP = "tt_um_rohen_engine"


def command(work, ys):
    result = subprocess.run(
        ["yosys", "-Q", "-p", ys],
        cwd=work,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stdout[-1600:])
    return result.stdout


def depth_after_mapping(folder):
    # ltp treats mapped library cells as opaque. Count graph levels from
    # primary inputs / Q, cutting all paths at the sequential cell boundary.
    cells = json.loads((folder / "graph.json").read_text())["modules"][TOP]["cells"]
    deps = {}
    for cell in cells.values():
        if cell["type"] == "$scopeinfo":
            continue
        assert cell["type"].startswith("sg13cmos5l_"), cell["type"]
        if "df" in cell["type"] or "lat" in cell["type"]:
            continue
        ins, outs = [], []
        for k, nets in cell["connections"].items():
            (outs if cell["port_directions"][k] == "output" else ins).extend(nets)
        for net in outs:
            deps[net] = ins

    @lru_cache(None)
    def depth(net):
        return (
            0 if net not in deps else 1 + max((depth(i) for i in deps[net]), default=0)
        )

    result = max(depth(n) for n in deps)
    assert 3 < result < 500
    return result


def capacity(folder):
    # Isolated single-write asynchronous-read RAM. No claim of integration.
    rows = []
    for kind, width, sizes in [
        ("instruction", 24, [32, 40, 48, 64]),
        ("event", 40, [16, 24, 32, 64]),
    ]:
        for n in sizes:
            bits = (n - 1).bit_length()
            code = f"""module bank(input clk,we,input [{bits - 1}:0] wr,rd,
                       input [{width - 1}:0] d,output [{width - 1}:0] q);
                reg [{width - 1}:0] mem [0:{n - 1}];
                always @(posedge clk) if (we) mem[wr]<=d;
                assign q=mem[rd];
            endmodule"""
            (folder / "bank.v").write_text(code)
            report = command(
                folder,
                "read_verilog bank.v; synth -top bank -noabc; dfflibmap -liberty slow.lib; abc -liberty slow.lib; stat -liberty slow.lib",
            )
            area = float(
                re.findall(r"Chip area for module .*?:\s*([.\d]+)", report)[-1]
            )
            rows.append([kind, n, width, area])
    with (folder / "banks.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["type", "entries", "bits", "cell_area_um2"])
        w.writerows(rows)


def explore(folder):
    folder.mkdir(exist_ok=True, parents=True)
    lib = folder / "slow.lib"
    if not lib.exists():
        urllib.request.urlretrieve(LIB, lib)
    assert hashlib.sha256(lib.read_bytes()).hexdigest() == HASH
    source = (ROOT / "src/project.v").read_text()
    assert source.count(OLD) == 1
    (folder / "miter.v").write_text(
        f"module m(input [3:0] sample,mask,levels,output same); assign same=({OLD})==({NEW}); endmodule"
    )
    assert "SUCCESS!" in command(
        folder, "read_verilog miter.v; prep -top m; sat -verify -prove same 1"
    )
    print("PASS masked equality for every binary input")
    rows = []
    for name, src in [("baseline", source), ("premask", source.replace(OLD, NEW))]:
        (folder / "top.v").write_text(src)
        if name == "premask":
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "test/v4_protocol.py"),
                    str(folder / "top.v"),
                ],
                check=True,
            )
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "test/v2_resilience.py"),
                    str(folder / "top.v"),
                ],
                check=True,
            )
        command(
            folder,
            f"read_verilog top.v; synth -flatten -top {TOP} -noabc; dfflibmap -liberty slow.lib; write_rtlil mapped.il",
        )
        for mhz in [50, 55, 60, 65]:
            ps = round(1e6 / mhz)
            log = command(
                folder,
                f"read_rtlil mapped.il; abc -liberty slow.lib -D {ps}; clean; stat -liberty slow.lib; read_liberty -lib slow.lib; write_json graph.json",
            )
            (folder / f"{name}-{mhz}.log").write_text(log)
            area = float(re.findall(r"Chip area for module .*?:\s*([.\d]+)", log)[-1])
            depth = depth_after_mapping(folder)
            rows.append([name, mhz, ps, area, depth])
            print(rows[-1], flush=True)
    with (folder / "mapping.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "logic",
                "requested_MHz",
                "target_ps",
                "cell_area_um2",
                "topological_depth",
            ]
        )
        w.writerows(rows)
    capacity(folder)


if __name__ == "__main__":
    explore(Path(sys.argv[1]).resolve())
