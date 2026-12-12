"""Check generated frames and decode retry records on RTL or a released netlist."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble
from decode_retry import decode
from frames import frame_source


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
        diagnostic = assemble((ROOT / "examples/diagnostic.asm").read_text())
        print(2, 0, len(diagnostic), diagnostic.hex(" "), file=output)
    return frames


def check_results(log, expected_frames):
    frames = set()
    matches = {}
    silent = False
    for line in log.splitlines():
        if line.startswith("FRAME "):
            frame = tuple(map(int, line.split()[1:]))
            assert frame not in frames, line
            frames.add(frame)
        elif line.startswith("MATCH "):
            attempt, sample, stamp, status, edge = map(int, line.split()[1:])
            key = attempt, sample
            assert key not in matches, line
            matches[key] = stamp
            assert edge == 14 + 20 * (attempt - 1) + sample + 2, line
            if attempt <= 64:
                assert decode(stamp, status, edge) == key, line
                assert decode(stamp, status, 1281) == key, line
                try:
                    decode(stamp, status, edge - 1)
                except ValueError:
                    pass
                else:
                    raise AssertionError(f"decoder accepted a premature read for {key}")
        elif line == "SILENT 7":
            silent = True
    assert frames == expected_frames and silent
    assert matches.keys() == {(a, s) for a in range(1, 66) for s in (3, 4, 5)}
    for kind in (3, 4):
        assert {value for k, value in frames if k == kind} == set(range(60))
    for sample in (3, 4, 5):
        assert matches[1, sample] == matches[65, sample]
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
    print("PASS 192 retry decodes at halt and deadline, 192 early rejections, "
          "three attempt-65 aliases, silence and invalid reads")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    args = parser.parse_args()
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
        check_results(result.stdout, expected)
