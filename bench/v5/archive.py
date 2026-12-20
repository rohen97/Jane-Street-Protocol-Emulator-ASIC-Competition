"""Pack reproducible CSV files or compare a fresh run with the saved evidence."""
import argparse
import gzip
from pathlib import Path

DEST = Path(__file__).resolve().parent / "results"


def archive(folder, save):
    for label in ("original", "stress"):
        for kind in ("cases", "pins"):
            raw = (folder / label / f"{kind}.csv").read_bytes()
            path = DEST / f"{label}-{kind}.csv.gz"
            if save:
                DEST.mkdir(exist_ok=True)
                path.write_bytes(gzip.compress(raw, mtime=0))
            if gzip.decompress(path.read_bytes()) != raw:
                raise ValueError(f"{path.name} changed")
    summary = (folder / "summary.csv").read_text()
    if save:
        (DEST / "summary.csv").write_bytes(summary.encode())
    if (DEST / "summary.csv").read_text() != summary:
        raise ValueError("summary changed")
    print("PASS original and stress scores and sampled traces match the archive")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--save", action="store_true", help="replace saved evidence")
    args = cli.parse_args()
    archive(args.folder, args.save)
