"""Validate replay records and publish the tables used by the viewer."""

import csv
import gzip
import json
from pathlib import Path
import sys
from collections import Counter
from statistics import median
from schedule import streams, boundaries

here = Path(__file__).resolve().parent
names = ["asic", "poll50", "pair50", "poll125", "pair125"]


def read(path):
    data = gzip.open(path, "rt") if path.suffix == ".gz" else path.open()
    with data:
        return [
            {k: v if k == "kind" else int(v) for k, v in row.items()}
            for row in csv.DictReader(data)
        ]


def clean(r, k):
    return r[k + "_quiet"] and r[k + "_data"]


def summary(rows, group):
    after = [
        r for prev, r in zip(rows, rows[1:]) if prev["bits"] < 24 and r["bits"] == 24
    ]
    for k in names:
        latency = sorted(r[k + "_first"] - 16 * r["half"] for r in after if clean(r, k))
        assert all(0 <= x for x in latency)
        yield [
            group,
            k,
            len(rows),
            sum(clean(r, k) for r in rows),
            sum(1 - r[k + "_quiet"] for r in rows),
            sum(1 - r[k + "_data"] for r in rows),
            sum(
                r[k + "_data"] and not r[k + "_quiet"] for r in rows if r["bits"] == 24
            ),
            len(after),
            len(latency),
            min(latency),
            median(latency),
            latency[(95 * len(latency) - 1) // 100],
            max(latency),
        ]


def validate(mixed, fixed, grid, ring, ps2):
    assert len(mixed) == len(fixed) == 10000 and len(grid) == 6210
    assert len(ps2) == 1024
    for i, r in enumerate(ps2):
        assert (r["byte"], r["mutation"]) == divmod(i, 4)
        assert r["tag"] == (0xEE if i % 4 else 0x51)
        if i % 4 == 0:
            assert int(f"{r['payload'] >> 2:08b}"[::-1], 2) == i // 4
    for i, (r, f, plan) in enumerate(zip(mixed, fixed, streams(), strict=True), 1):
        assert r["id"] == f["id"] == i
        assert (
            tuple(r[k] for k in ("kind", "cmd", "bits", "half", "gap", "offset"))
            == plan
        )
        assert all(r[key] == f[key] for key in ("bits", "start", "half", "gap"))
        assert r["busy"] == 3 and f["busy"] & 1
        assert clean(r, "asic") and clean(f, "asic"), r
        assert r["trigger"] == (4 if r["cmd"] == 165 else 0) and not f["trigger"]
        if r["bits"] == 24:
            # Deliberate loss is injected at the receiver, after pin scoring.
            # A monitor seeing no driven samples must report a missing word.
            word = r["asic_value"]
            observed = None if r["kind"] == "drop" or r["asic_missing"] else word
            outcome = (
                "missing"
                if observed is None
                else "error"
                if observed == 65535
                else "parity"
                if observed.bit_count() % 2
                else "ordinary"
            )
            assert outcome == {
                "drop": "missing",
                "fault": "parity",
                "error": "error",
            }.get(r["kind"], "ordinary")
    assert len(ring) == 16 and ring[-7]["tag"] == 253 and ring[-5]["tag"] == 241
    assert ring[-5]["payload"] & 255 == 165 and ring[0]["cursor"] & 224 == 224
    for r, plan in zip(grid, boundaries(), strict=True):
        assert (
            tuple(r[k] for k in ("kind", "cmd", "bits", "half", "gap", "offset"))
            == plan
        )
        assert clean(r, "asic") == int(r["half"] >= 200), r


def table(path, columns, rows):
    with path.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(columns.split())
        out.writerows(rows)


def publish(root, dest):
    dest.mkdir(exist_ok=True, parents=True)

    def records(name):
        path = root / (name + ".csv")
        if path.is_file() and root != dest:
            (dest / (path.name + ".gz")).write_bytes(
                gzip.compress(path.read_bytes(), mtime=0)
            )
        return read(dest / (path.name + ".gz"))

    mixed, fixed, grid, ring, ps2, control = map(
        records, ["mixed", "fixed", "boundary", "mixed-events", "ps2", "fixed-events"]
    )
    validate(mixed, fixed, grid, ring, ps2)
    stats = list(summary(mixed, "mixed")) + list(summary(fixed, "fixed"))
    table(
        dest / "summary.csv",
        "stream engine attempts clean early incorrect hidden_full next_full next_clean min_ns median_ns p95_ns max_ns",
        stats,
    )
    groups = {}
    for r in grid:
        cell = groups.setdefault((r["half"], r["gap"]), [0] * 5)
        for i, k in enumerate(names):
            cell[i] += clean(r, k)
    table(
        dest / "boundary.csv",
        "half_ns gap_ns " + " ".join(names),
        [[*key, *values] for key, values in groups.items()],
    )
    # Store only what the browser needs. All raw probes remain in the CSVs.
    demo = {
        "map": [[*key, *v] for key, v in groups.items()],
        "stats": stats,
        "events": [[r["slot"], r["tick"], r["tag"], r["payload"]] for r in ring],
        "runs": [
            [
                r["kind"],
                r["cmd"],
                r["bits"],
                r["half"],
                r["gap"],
                r["trigger"],
                *[
                    [
                        r[k + "_quiet"],
                        r[k + "_data"],
                        r[k + "_value"],
                        r[k + "_missing"],
                        r[k + "_first"],
                    ]
                    for k in names
                ],
            ]
            for r in mixed
        ],
    }
    if (here / "template.html").exists():
        page = (here / "template.html").read_text(encoding="utf8")
        (dest / "viewer.html").write_bytes(
            page.replace(
                "/*records*/", json.dumps(demo, separators=(",", ":"))
            ).encode()
        )
    print("PASS", Counter(r["kind"] for r in mixed))
    print("PASS trace, schedules, PS/2 classification and speed boundary")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    publish(Path(sys.argv[1]), Path(sys.argv[2]))
