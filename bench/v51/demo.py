"""Combine the two captured runs. Only retain the 8-bit cut at 280 ns."""

import csv, gzip, json, sys
from pathlib import Path
from collections import defaultdict

here = Path(__file__).resolve().parent
source = here.parent / "v5/results"
live = Path(sys.argv[1]) / "live/original"


def read(name, new):
    stream = (
        (live / (name + ".csv")).open()
        if new
        else gzip.open(source / f"original-{name}.csv.gz", "rt")
    )
    with stream:
        for row in csv.DictReader(stream):
            yield {k: int(v) for k, v in row.items()}


def capture(new):
    rows = {
        r["id"]: r
        for r in read("cases", new)
        if r["id"] >= 180
        and r["bit"] == 8
        and r["half"] == 14
        and r["phase"] in (1, 11)
    }
    traces = defaultdict(list)
    for p in read("pins", new):
        if p["id"] in rows:
            traces[p["id"]].append(p)

    def lane(i, key):
        a = []
        for p in traces[i]:
            t = (p["t"] - rows[i]["release"]) * 1.25
            if t > 720:
                break
            if t <= -80:
                a = [[-80, p[key]]]
            elif p[key] != a[-1][1]:
                a.append([t, p[key]])
        r = rows[i]
        return [a] + [r[key + "_" + k] for k in ("prefix", "quiet", "word")]

    return rows, lane


old, base = capture(False)
current, now = capture(True)
assert len(old) == len(current) == 160
data = {}
for i, r in old.items():
    assert all(current[i][k] == v for k, v in r.items() if not k.startswith("v5_"))
    data[i] = [
        r["gap"] * 1.25,
        r["stop"],
        r["phase"],
        r["word"],
        base(i, "v4"),
        base(i, "v5"),
        now(i, "v5"),
        base(i, "pio"),
        base(i, "dual"),
    ]
page = (here / "template.html").read_text(encoding="utf8")
(here / "viewer.html").write_bytes(
    page.replace("/*records*/", json.dumps(data, separators=(",", ":"))).encode()
)
