"""Compile and run a pin-only Icarus testbench on RTL or supplied gate sources."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def simulate(top: str, work: Path, sources: list[Path]) -> str:
    if not __debug__:
        raise RuntimeError("Run the pin checks with Python assertions enabled")
    sources = sources or [ROOT / "src/project.v"]
    subprocess.run(["iverilog", "-g2012", "-DFUNCTIONAL", "-DSIM", "-s", top,
                    "-o", work / "sim", *sources, ROOT / f"test/{top}.v"], check=True)
    result = subprocess.run(["vvp", "sim"], cwd=work, text=True, stdout=subprocess.PIPE,
                            # A routed 3,253-register model can take many minutes.
                            timeout=7200)
    if result.returncode:
        raise RuntimeError(result.stdout[-1200:])
    return result.stdout
