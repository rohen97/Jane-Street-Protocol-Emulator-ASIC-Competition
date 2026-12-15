"""Check generated frames and decode retry records on RTL or a released netlist."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble
from decode_retry import decode
from frames import frame_source
from plan_probe import Probe, plan


def write_images(path):
    frames = set()
    with path.open("w", encoding="ascii") as output:
        for kind, protocol, limit in [(0, "uart", 256), (1, "lin", 60)]:
            for value in range(limit):
                try:
                    source = frame_source(protocol, value, 4)
                except ValueError as error:
                    if kind != 1 or "exceeds" not in str(error):
                        raise
                    continue
                image = assemble(source)
                frames.add((kind, value))
                print(kind, value, len(image), image.hex(" "), file=output)
        for value in range(60):
            for kind, part in [(3, "lin-sync"), (4, "lin-pid")]:
                image = assemble(frame_source(part, value, 4))
                print(kind, value, len(image), image.hex(" "), file=output)
                frames.add((kind, value))
        for kind, name, samples in [(2, "diagnostic", 3), (5, "late_probe", 4)]:
            image = assemble((ROOT / f"examples/{name}.asm").read_text())
            probe = plan(25_000_000, 500, 64, samples)
            assert probe.deadline == 1281 and assemble(probe.source()) == image
            print(kind, 0, len(image), image.hex(" "), file=output)
    return frames


def check_results(log, expected_frames, csv_path):
    frames = set()
    matches = {5: {}, 6: {}}
    silent = set()
    boundaries = {}
    late_records = []
    for line in log.splitlines():
        if line.startswith("FRAME "):
            frame = tuple(map(int, line.split()[1:]))
            assert frame not in frames, line
            frames.add(frame)
        elif line.startswith("MATCH "):
            limit, attempt, sample, stamp, status, edge = map(int, line.split()[1:])
            late = limit == 6
            key = attempt, sample
            assert key not in matches[limit], line
            matches[limit][key] = stamp
            if late and attempt <= 64:
                late_records.append((attempt, sample, stamp, edge))
            assert edge == (13 if late else 14) + 20 * (attempt - 1) + sample + 2, line
            if attempt <= 64:
                assert decode(stamp, status, edge, late=late) == key, line
                assert decode(stamp, status, 1281, late=late) == key, line
                try:
                    decode(stamp, status, edge - 1, late=late)
                except ValueError:
                    pass
                else:
                    raise AssertionError(f"decoder accepted a premature read for {key}")
        elif line.startswith("SILENT "):
            limit, status = map(int, line.split()[1:])
            assert status == 7
            silent.add(limit)
        elif line.startswith("BOUNDARY "):
            limit, delay, status, stamp = map(int, line.split()[1:])
            assert status in (7, 9)
            reply = decode(stamp, status, 22, late=limit == 6) if status == 9 else None
            boundaries[limit, delay] = reply
    assert frames == expected_frames and silent == {5, 6}
    assert boundaries == {
        (5, 119): (1, 5), (5, 121): None, (5, 159): None, (5, 161): None,
        (6, 119): (1, 5), (6, 121): (1, 6), (6, 159): (1, 6), (6, 161): None,
    }, boundaries
    for kind in (3, 4):
        assert {value for k, value in frames if k == kind} == set(range(60))
    for limit, records in matches.items():
        phases = range(3, limit + 1)
        assert records.keys() == {(a, s) for a in range(1, 66) for s in phases}
        lookup = plan(25_000_000, 500, 64, limit - 2).table()
        assert all(lookup[stamp] == pair for pair, stamp in records.items() if pair[0] <= 64)
        for sample in phases:
            assert records[1, sample] == records[65, sample]
    assert {s for (a, _), s in matches[6].items() if a <= 64} == set(range(256))
    for invalid in [(17, 9, 1282), (17, 7, 1281), (20, 9, 1281), (17, 9, 18)]:
        try:
            decode(*invalid)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid result {invalid}")
    identifiers = sorted(value for kind, value in frames if kind == 1)
    assert sum(kind == 0 for kind, _ in frames) == 256
    assert identifiers == [0, 1, 3, 4, 6, 8, 14, 15, 24, 28, 31, 32, 34, 39, 44, 48, 56, 59]
    print("PASS all 256 UART values")
    print(f"PASS {len(identifiers)}/60 LIN headers fit and passed. IDs {identifiers}")
    print("PASS 60/60 LIN headers with one timed reload each")
    print("PASS 192 original and 256 late-probe decodes at halt and deadline, "
          "448 early rejections, seven attempt-65 aliases, silence and invalid reads")
    print("PASS first request (25 MHz)     119 ns   121 ns   159 ns   161 ns")
    for limit, name in [(5, "original"), (6, "late probe")]:
        samples = [boundaries[limit, ns] for ns in (119, 121, 159, 161)]
        print(f"     {name:24}", *(f"{r.sample if r else 'miss':>7}" for r in samples))
    if csv_path:
        with csv_path.open("w", encoding="ascii", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["attempt", "sample", "stamp", "halt_edge"])
            writer.writerows(late_records)


def check_planner():
    # A 19-clock loop is electrically long enough but loses information.
    assert plan(25_000_000, 500, 27, 4) == Probe(12, 4, 27)
    assert plan(25_000_000, 500, 28, 4) == Probe(13, 4, 28)
    for args in [(25_000_000, 500, 65, 4), (25_000_000, 2601, 1, 1),
                 (25_000_000, 500, 1, 63)]:
        try:
            plan(*args)
        except ValueError:
            continue
        raise AssertionError(f"accepted impossible constraints {args}")
    print("PASS probe planner, first collision and infeasible requests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    parser.add_argument("--csv", type=Path, help="write late-probe pin results")
    args = parser.parse_args()
    check_planner()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        expected = write_images(work / "images.txt")
        sources = args.sources or [ROOT / "src/project.v"]
        subprocess.run(["iverilog", "-g2012", "-DFUNCTIONAL", "-DSIM", "-s", "program_matrix",
                        "-o", work / "sim", *sources, ROOT / "test/program_matrix.v"], check=True)
        result = subprocess.run(["vvp", "sim"], cwd=work, text=True, stdout=subprocess.PIPE,
                                timeout=240)
        if result.returncode:
            sys.exit(result.stdout[-1000:])
        check_results(result.stdout, expected, args.csv)
