"""Save checked SPI pin measurements from the existing reactive simulation."""
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test"))
from pin_sim import simulate
from v2_reactive import responder, trigger


def capture():
    check = runpy.run_path(str(ROOT / "test/v2_reactive.py"))["check"]
    with TemporaryDirectory() as folder:
        work = Path(folder)
        with (work / "reactive.hex").open("w", encoding="ascii") as f:
            for program in (responder(), trigger()):
                print(len(program), *(f"{word:06x}" for word in program), file=f)
        log = simulate("v2_reactive", work, [])
        check(log)
    rows = [line for line in log.splitlines() if line.startswith("EXCHANGE ")]
    (ROOT / "docs/verification/v2/trigger.txt").write_text(
        "\n".join(rows) + "\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    capture()
