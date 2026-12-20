"""Drive the simulator interactively. Do not open the exhaustive labels until the end."""

from itertools import product
from pathlib import Path
from subprocess import Popen, PIPE
import sys
import tempfile
from search import GAPS, learn, save
from inputs import WORDS


def main(folder):
    # The table generation loop encounters these strata when gap = 5 ns.
    lines = list(
        product((0, 1), (10, 12, 14, 16, 18), range(1, 16), range(1, 16, 2), range(4))
    )
    assert len(lines) == 4800
    results = []
    predictions = []
    with (
        tempfile.TemporaryDirectory() as tmp,
        Popen(
            [str(folder / "build/Vpair"), "--query"],
            cwd=tmp,
            stdin=PIPE,
            stdout=PIPE,
            text=True,
        ) as sim,
    ):
        sim.stdin.write((folder / "programs").read_text())
        for target, bit in [("v3", 1), ("pio", 2), ("dual", 3)]:
            prior = [1] * (len(GAPS) + 1)
            for idx, (stop, h, cut, phase, w) in enumerate(lines):
                steps = []

                def query(j):
                    # One feedback bit controls the next question. No reuse between targets.
                    print(w, cut, stop, h, phase, GAPS[j], file=sim.stdin, flush=True)
                    answer = (int(sim.stdout.readline()) >> bit) & 1
                    steps.append((GAPS[j], answer))
                    return answer

                k = learn(query, prior)
                prior[k] += 1
                results.append(
                    dict(
                        target=target,
                        line=idx,
                        stop=stop,
                        half=h,
                        cut=cut,
                        phase=phase,
                        word=WORDS[w],
                        steps=" ".join(f"{g}={a}" for g, a in steps),
                        first_gap=GAPS[k] if k < len(GAPS) else "none",
                    )
                )
                predictions.append((target, idx, k))
        sim.stdin.close()
        assert sim.wait(timeout=10) == 0
    # A nonmonotone counterexample must fail the independent audit.
    import csv

    with (folder / "cases.csv").open() as stream:
        table = list(csv.DictReader(stream))[180:]
    for target, idx, k in predictions:
        for j, g in enumerate(GAPS):
            row = table[idx + len(lines) * j]
            stop, h, cut, phase, w = lines[idx]
            assert (
                int(row["stop"]),
                int(row["half"]),
                int(row["bit"]),
                int(row["phase"]),
                int(row["word"]),
            ) == (stop, h, cut, phase, WORDS[w])
            expected = all(
                int(row[target + "_" + field]) for field in ("prefix", "quiet", "word")
            )
            assert int(row["gap"]) == g and expected == (j >= k), (target, idx, g)
    save(folder, "active.csv", results)
    for target in ("v3", "pio", "dual"):
        print(
            "PASS",
            target,
            sum(len(r["steps"].split()) for r in results if r["target"] == target),
            "live simulator queries, 48000 audited outcomes",
        )
    hole = [j >= 3 and j != 7 for j in range(10)]
    threshold = learn(hole.__getitem__, [1] * 11)
    assert any((j >= threshold) != hole[j] for j in range(10))
    print("PASS negative control: an isolated later failure defeats a threshold model")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
