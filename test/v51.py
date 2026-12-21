from pathlib import Path
from tempfile import TemporaryDirectory
import sys, subprocess, random

sys.path.insert(0, str(Path("tools").resolve()))
from resilience import host_bytes
from assemble_v2 import assemble


def frame(command=0x25, prefix=16, stop=0, gap=26, h=16, extra=7, bits=8):
    a = []
    for b in range(bits + prefix):
        p = 4 * int(b < bits and (command & (128 >> b)) != 0)
        a += [(p, h, 2 if b < bits else 0), (p + 2, h, 2 if b < bits else 1)]
    if prefix < 16:
        a.append((stop, extra, 0))
    a.append((33 + stop, gap, 3))
    return a


def narrow(cut, stop=0):
    a = frame(0x25, prefix=cut, stop=stop)[:-1]
    b = frame(0xA5)
    p, dt, fl = b[0]
    b[0] = p, dt, 4
    return a + b + frame(0x00)


def run(cases):
    files = sys.argv[1:] or ["src/project.v"]
    with TemporaryDirectory() as td:
        t = Path(td)
        (t / "probe.v").write_text(Path("test/v51.v").read_text())
        with (t / "in.txt").open("w") as f:
            for idx, (name, img, pattern) in enumerate(cases):
                data = host_bytes(*img)
                print(idx, len(data), *data, len(pattern), file=f)
                for seg in pattern:
                    print(*seg, file=f)
        cmd = [
            "iverilog",
            "-g2012",
            "-DFUNCTIONAL",
            "-DSIM",
            "-o",
            "probe",
            "-s",
            "probe",
            *[str(Path(x).resolve()) for x in files],
            "probe.v",
        ]
        subprocess.run(cmd, cwd=t, check=True)
        output = subprocess.check_output(
            ["vvp", "probe"], cwd=t, text=True, timeout=7200
        )

        lines = [l for l in output.splitlines() if l.startswith("CASE")]
        for line, (name, _, _), (words, marks) in zip(
            lines, cases, expected, strict=True
        ):
            fields = line.split()
            assert (
                [x[6:] for x in fields if x.startswith("reply=")] == words
                and "early=0" in fields
                and "busy=11" in fields
                and f"triggerTicks={marks}" in fields
            ), (name, line)
            if name in ("late cut", "late fault"):
                tags = fields[-1].split("=")[1].strip(",").split(",")
                assert len(tags) == 16 and "f1" in tags and "fe" not in tags, line
                assert ("fd" in tags) == (name == "late cut"), line
                assert "cursor=e" in line, line
        print(version, len(lines), "live sessions passed")


version = "v52" if "--v52" in sys.argv else "v51"
if version == "v52":
    sys.argv.remove("--v52")
img = [
    assemble(Path(x).read_text())
    for x in (f"bench/{version}/sensor.asm", "examples/v2/trigger.asm")
]
cases = []
expected = []


def check(name, pat, words, marks=4):
    cases.append((name, img, [(33, 10, 0)] + pat))
    expected.append((words, marks))


check("idle", frame(gap=5000) + frame(0xA5) + frame(0), ["5560", "5561", "ffff"])
for cut in (1, 8, 15):
    check(cut, narrow(cut), ["5561", "ffff"])
if not sys.argv[1:]:
    check(
        "ms",
        frame(gap=50000) + frame(gap=50000) + frame(gap=50000) + frame(165),
        ["5560"] * 3 + ["5561"],
    )
    rng = random.Random(517)
    for cmd in range(256):
        a = frame(cmd, h=rng.randrange(14, 26), gap=rng.randrange(30, 300))
        check(
            cmd,
            a + frame(h=15),
            [{37: "5560", 165: "5561"}.get(cmd, "ffff"), "5560"],
            4 * int(cmd == 165),
        )
    for bits in range(1, 8):
        check(bits, frame(165, bits=bits, prefix=0) + frame(165), ["0000", "5561"])
    for gap in [1, 2, 4, 8, 26]:
        check(("gap", gap), frame(prefix=8, gap=gap) + frame(), ["0055", "5560"], 0)
    for gap in [26, 5000, 50000]:
        check(("idle", gap), frame(gap=gap) + frame(), ["5560", "5560"], 0)
    a = frame(prefix=8)[:-1]
    b = frame()
    b[0] = (0, 16, 4)
    check("short read", a + b, ["5560"], 0)
if version == "v52":
    # No SCK edges, then enough idle time to expose the old terminal timeout.
    for width in range(1, 9) if not sys.argv[1:] else (2,):
        for phase in (0, 1):
            check(
                ("empty", width, phase),
                [(33, phase, 0), (0, width, 0), (33, 5000, 0)] + frame(),
                ["5560"],
                0,
            )
    check(
        "late cut",
        frame() * 8 + frame(prefix=8) + frame(165) + frame() * 2,
        ["5560"] * 8 + ["0055", "5561", "5560", "5560"],
    )
    check(
        "late fault",
        frame() * 8 + frame(165) + frame() * 3,
        ["5560"] * 8 + ["5561", "5560", "5560", "5560"],
    )
    if not sys.argv[1:]:
        check(
            "repeated empty",
            [(0, 2, 0), (33, 12, 0)] * 500 + [(33, 5000, 0)] + frame(),
            ["5560"],
            0,
        )
run(cases)
