"""Reuse the frozen sweep, changing only the second responder image."""

from pathlib import Path
import subprocess, sys, csv
from collections import Counter

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "v4"))
from inputs import WORDS, host_bytes
from assemble_v2 import assemble


def run(root, version="v51"):
    image = here.parent / version / "sensor.asm"
    lines = (root / "programs").read_text().splitlines()
    for i, w in enumerate(WORDS):
        a = assemble(image.read_text().replace("LOAD 0x5560", f"LOAD {w}"))
        b = assemble(Path("examples/v2/trigger.asm").read_text())
        data = host_bytes(a, b)
        lines[3 + i * 3] = lines[4 + i * 3]
        lines[4 + i * 3] = " ".join(map(str, [len(data), *data]))
    out = root / ("live" if version == "v51" else version)
    out.mkdir(exist_ok=True)
    for group in ["original", "stress"]:
        folder = out / group
        folder.mkdir(exist_ok=True)
        subprocess.run(
            [root / "build/Vpair", group, "--live"],
            cwd=folder,
            input="\n".join(lines) + "\n",
            text=True,
            check=True,
        )
        scores = Counter()
        with (
            (folder / "cases.csv").open() as f,
            (root / group / "cases.csv").open() as old,
        ):
            for r, ref in zip(csv.DictReader(f), csv.DictReader(old), strict=True):
                assert all(r[k] == v for k, v in ref.items() if not k.startswith("v5_"))
                label = (
                    "controls" if group == "original" and int(r["id"]) < 180 else group
                )
                scores[label] += all(
                    r["v5_" + k] == "1" for k in ("prefix", "quiet", "word")
                )
        print(version, scores, flush=True)
        assert scores == (
            {"controls": 180, "original": 48000}
            if group == "original"
            else {"stress": 96000}
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), *sys.argv[2:])
