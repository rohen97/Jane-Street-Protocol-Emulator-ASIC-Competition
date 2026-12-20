"""Find the first safe gap by querying a digital experiment. Audit on all withheld gaps."""

import argparse
import csv
import math
from pathlib import Path
import random

TARGETS = ("v2", "v3", "pio", "dual", "gate")
GAPS = (4, 10, 16, 24, 32, 48, 64, 96, 128, 416)
STRATA = ("bit", "stop", "half", "phase", "word")
N = len(GAPS)


def clean(row, target):
    return all(row[target + "_" + k] for k in ("prefix", "quiet", "word"))


def boundary(ask):
    """Return the lowest passing index under monotonicity, or N if none pass."""
    lo, hi = -1, N
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ask(mid):
            hi = mid
        else:
            lo = mid
    return hi


def fixed(ask, order):
    seen = [i for i in order if ask(i)]
    return min(seen, default=N)


def learn(ask, prior):
    """Weighted binary search. Split posterior mass on the 11 possible thresholds."""
    lo, hi = 0, N
    while lo < hi:
        mid = min(
            range(lo, hi),
            key=lambda i: abs(sum(prior[lo : i + 1]) - sum(prior[i + 1 : hi + 1])),
        )
        if ask(mid):
            hi = mid
        else:
            lo = mid + 1
    return hi


def experiment(data, key, seed=173, prior=None):
    # The policy sees only answers to questions it has asked. Audit later.
    choices = []

    def ask(i):
        assert 0 <= i < N and i not in choices
        choices.append(i)
        return data[i]

    if key == "adaptive":
        cut = boundary(ask)
    elif key == "weighted":
        cut = learn(ask, prior)
    elif key == "early":
        cut = fixed(ask, [0, 1, 2])
    elif key == "grid":
        cut = fixed(ask, [0, 3, 6, 9])
    elif key == "random":
        cut = fixed(ask, random.Random(seed).sample(range(N), 4))
    else:
        cut = fixed(ask, range(N))
    wrong = [j for j in range(N) if (j >= cut) != data[j]]
    return choices, cut, wrong


def save(folder, name, rows):
    with (folder / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def analyse(folder):
    with (folder / "cases.csv").open() as f:
        table = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(f)]
    assert [r["id"] for r in table] == list(range(48180))
    sweep = table[180:]
    grouped = {}
    for r in sweep:
        key = tuple(r[k] for k in STRATA)
        line = grouped.setdefault(key, {})
        assert r["gap"] not in line
        line[r["gap"]] = r
    assert len(grouped) == 4800 and all(
        sorted(x) == list(GAPS) for x in grouped.values()
    )
    # Also check the constant-speed region in which both prefixes always work.
    report = []
    for group, cases in [
        ("legacy", table[:180]),
        ("full", sweep),
        ("half>=14", [r for r in sweep if r["half"] >= 14]),
    ] + [(f"{g * 1.25:g}ns", [r for r in sweep if r["gap"] == g]) for g in GAPS]:
        for who in TARGETS:
            ok = [r for r in cases if clean(r, who)]
            delays = sorted((r["last"] - r["release"]) / 800 for r in ok)

            def q(p):
                return (
                    round(delays[math.ceil(len(delays) * p) - 1], 6) if delays else ""
                )

            report.append(
                dict(
                    group=group,
                    program=who,
                    n=len(cases),
                    prefix=sum(r[who + "_prefix"] for r in cases),
                    word=sum(r[who + "_word"] for r in cases),
                    quiet=sum(r[who + "_quiet"] for r in cases),
                    clean=len(ok),
                    hidden=sum(
                        r[who + "_word"] and not r[who + "_quiet"] for r in cases
                    ),
                    median_us=q(0.5),
                    p95_us=q(0.95),
                    p99_us=q(0.99),
                )
            )
    save(folder, "summary.csv", report)
    scores = []
    witnesses = []
    for target in ("v3", "pio", "dual"):
        series = [[clean(line[g], target) for g in GAPS] for line in grouped.values()]
        for method in ("exhaustive", "random", "grid", "early", "adaptive", "weighted"):
            prior = [1] * (N + 1)
            calls = wrong = unsafe = missed = exact = nonmono = 0
            for i, values in enumerate(series):
                # Exhaustive lookup retains every label, even a nonmonotone one.
                asks, cut, errors = experiment(values, method, 173 + i, prior)
                # Online update using only this policy's inferred threshold.
                if method == "weighted":
                    prior[cut] += 1
                if method == "exhaustive":
                    errors = []
                calls += len(asks)
                wrong += len(errors)
                unsafe += sum(not values[j] for j in errors)
                missed += sum(values[j] for j in errors)
                exact += int(not errors)
                nonmono += int(any(a and not b for a, b in zip(values, values[1:])))
                if method == "adaptive" and (i % 240 == 0 or errors):
                    witnesses.append(
                        dict(
                            program=target,
                            line=i,
                            asked=" ".join(str(GAPS[j]) for j in asks),
                            outcomes="".join(str(int(values[j])) for j in asks),
                            predicted_first=GAPS[cut] if cut < N else "none",
                            truth="".join(str(int(v)) for v in values),
                        )
                    )
            scores.append(
                dict(
                    program=target,
                    policy=method,
                    queries=calls,
                    exact_lines=exact,
                    nonmonotone=nonmono,
                    wrong=wrong,
                    false_safe=unsafe,
                    false_fail=missed,
                )
            )
    save(folder, "policies.csv", scores)
    save(folder, "queries.csv", witnesses)
    for r in scores:
        print(*r.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    analyse(parser.parse_args().folder)
