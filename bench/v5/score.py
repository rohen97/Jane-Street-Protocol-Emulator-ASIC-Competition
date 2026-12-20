"""Check every old vector against V4 and re-emulate selected PIO traces."""
from collections import defaultdict
import csv
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v4"))
from audit import pins, read  # noqa: E402

TARGETS = ("v4", "v5", "pio", "dual", "gate")
GAPS = [8, 16, 24, 32, 40, 56, 64, 80, 96, 100, 104, 120, 136, 152, 158, 160, 162, 240, 320, 1280]


def audited_controls(rows):
    with gzip.open(HERE.parent / "v4/results/cases.csv.gz", "rt") as f:
        for i, (new, old) in enumerate(zip(rows, csv.DictReader(f), strict=True)):
            for key, value in new.items():
                if key.startswith("v5_"):
                    continue
                expected = int(old[key.replace("v4_", "v3_")])
                assert value == expected, (i, key, value, expected)
    print("PASS 48,180 inputs, frozen ASIC and all three PIO scores against V4", flush=True)


def emulate(rows, traces, period):
    checked = 0
    for i, steps in traces.items():
        if period == 16 and i < 180 and i % 11:
            continue
        j, sampled = 0, []
        for t in range(period // 2, rows[i]["end"], period):
            while j + 1 < len(steps) and steps[j + 1][0] <= t:
                j += 1
            sampled.append(steps[j])
        bus = [s[1] for s in sampled]
        expected = [s[4:6] for s in sampled]
        assert list(pins(bus, rows[i]["word"])) == expected, i
        checked += 1
    print("PASS", checked, "PIO and helper waveforms against pioemu", flush=True)
    assert checked == (177 if period == 16 else 80)


def clean(r, target):
    return all(r[f"{target}_{k}"] for k in ("prefix", "quiet", "word"))


def summarize(out, group, rows):
    for target in TARGETS:
        counts = [sum(r[f"{target}_{k}"] for r in rows) for k in ("prefix", "quiet", "word")]
        passed = sum(clean(r, target) for r in rows)
        hidden = sum(r[f"{target}_word"] and not r[f"{target}_quiet"] for r in rows)
        out.writerow([group, target, len(rows), *counts, passed, hidden])
        if "ns" not in group:
            print(group, target, passed, "/", len(rows), "clean,", hidden, "hidden")
    return [r["id"] for r in rows if not clean(r, "v5")]


def check(root):
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    failures = {}
    with (root / "summary.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["group", "target", "n", "prefix", "quiet", "word", "clean", "hidden"])
        for label, period in [("original", 16), ("stress", 160)]:
            rows, traces = read(root / label)
            assert [r["id"] for r in rows] == list(range(48180 if period == 16 else 96000))
            if label == "original":
                audited_controls(rows)
                failures["legacy"] = summarize(out, "legacy", rows[:180])
            else:
                vectors = {(r["gap"], r["bit"], r["stop"], r["half"], r["phase"], r["word"]) for r in rows}
                assert len(vectors) == 96000
                assert sorted({r["gap"] for r in rows}) == GAPS
                assert all(r["select"] - r["release"] == r["gap"] and
                           r["last"] - r["select"] == 47 * (28 - r["half"]) * period
                           for r in rows)
            emulate(rows, traces, period)
            if label == "original":
                rows = rows[180:]
            failures[label] = summarize(out, label, rows)
            # Limit the comparison to speeds with no prefix losses for a second view.
            common = [r for r in rows if r["half"] >= 14 and (label == "original" or r["half"] == 14)]
            assert all(r[t + "_prefix"] for t in TARGETS for r in common)
            summarize(out, label + "_common", common)
            groups = defaultdict(list)
            for r in rows:
                groups[r["gap"]].append(r)
            for gap, part in sorted(groups.items()):
                assert len(part) == 4800
                summarize(out, f"{label}_{20 * gap / period:g}ns", part)
            del rows, traces, groups, common
    assert not any(failures.values()), {k: (len(v), v[:5]) for k, v in failures.items()}


if __name__ == "__main__":
    check(Path(sys.argv[1]))
