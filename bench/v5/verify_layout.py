"""Check the V5 archive against the branch and published physical evidence.

Pass the original tt_submission.zip from Actions. Optional arguments check
the asynchronous paths in GDS_logs.zip and the pinned Liberty tables.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/verification/d317613"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(package, logs, libdir):
    digest = (REPORT / "SHA256SUMS").read_text().split()[0]
    require(sha256(package.read_bytes()).hexdigest() == digest, "Wrong archive checksum")
    with ZipFile(package) as z, tempfile.TemporaryDirectory() as tmp:
        require(z.testzip() is None, "ZIP integrity failure")
        for name in ("src/project.v", "src/config.json", "info.yaml"):
            actual = z.read(name).decode().replace("\r\n", "\n")
            require(actual == (ROOT / name).read_text(encoding="utf8"), f"{name} changed")
        for path in ("commit_id.json", "pdk.json", "stats/metrics.csv"):
            actual = z.read("tt_submission/" + path).decode().replace("\r\n", "\n")
            require(actual == (REPORT / Path(path).name).read_text(), f"{path} changed")
        config = json.loads(z.read("tt_submission/resolved.json"))
        require(config["CLOCK_PERIOD"] == 20, "Expected a 20 ns clock")
        for suffix in ("gds", "lef", "v", "nom.spef"):
            require(z.getinfo(f"tt_submission/tt_um_rohen_engine.{suffix}").file_size > 0, suffix)
        subprocess.run([sys.executable, "-B", ROOT / "test/check_timing.py", REPORT / "metrics.csv"],
                       check=True)
        netlist = Path(tmp) / "dut.v"
        netlist.write_bytes(z.read("tt_submission/tt_um_rohen_engine.v"))
        for script, arg, report in [
            ("async_paths.py", logs, "async-paths.csv"),
            ("cells.py", libdir, "cells.csv"),
        ]:
            if arg is None:
                continue
            result = subprocess.check_output(
                [sys.executable, "-B", Path(__file__).with_name(script), netlist, arg], text=True
            )
            require(result == (REPORT / report).read_text(), f"{report} changed")
            print("PASS", report)
    print("PASS V5 archive, matched RTL, layout settings and three-corner timing")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package", type=Path)
    cli.add_argument("--logs", type=Path)
    cli.add_argument("--libdir", type=Path)
    args = cli.parse_args()
    verify(args.package, args.logs, args.libdir)
