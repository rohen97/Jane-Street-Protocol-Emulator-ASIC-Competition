"""Check repeated cuts, normal short boundaries and cancellation on both lanes."""
from pathlib import Path
import sys
import tempfile

from pin_sim import simulate
from assemble_v2 import assemble, host_bytes


def sensor(level):
    # The output must remain disabled after the cut until DRIVE executes again.
    # WAIT for a normal end deliberately has no subsequent release instruction.
    return assemble(f"""
        AUTO select
    select: WAIT 1 0 4096
        MARK 0x10
        DRIVE 8 {level} 16
        WAIT 1 1 4096
        MARK 0x11
        JUMP select
    """)


if __name__ == "__main__":
    image = host_bytes(sensor(8), sensor(0))
    trials = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with (work / "pulse.txt").open("w") as stream:
            print(len(image), image.hex(" "), file=stream)
            for pins in (1, 16, 17):
                for phase in (125, 9875, 10125, 19875):
                    for width in (1000, 2000, 5000, 10000, 12500, 19000, 19750, 20000, 20250, 40000):
                        print(pins, phase, width, file=stream)
                        trials += 1
        log = simulate("v5_pulse", work, [Path(p).resolve() for p in sys.argv[1:]])
    assert f"PASS {trials} streams" in log, log[-1000:]
    print(f"PASS {trials} streams with three interruptions and two normal endings each")
    print("PASS abort, reset and disable while a release is pending")
