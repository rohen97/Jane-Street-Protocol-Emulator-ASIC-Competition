"""1-Wire reset, presence, absence and stuck bus through the public pins."""
from pathlib import Path
import sys
import tempfile

from pin_sim import ROOT, simulate
from assemble_v2 import assemble, host_bytes

image = host_bytes(assemble((ROOT / "examples/v2/presence.asm").read_text()), [])
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    (work / "presence.hex").write_text(image.hex(" "))
    log = simulate("v2_presence", work, list(map(Path, sys.argv[1:])))
    assert "PASS presence" in log
    print(log)
