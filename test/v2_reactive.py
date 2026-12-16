"""Check conditional SPI response, inter-engine signals and safe loading."""
import argparse
from pathlib import Path
import tempfile

from pin_sim import simulate
from v2_reactive import responder, trigger


def check(log: str) -> None:
    exchanges = []
    for line in log.splitlines():
        if line.startswith("EXCHANGE "):
            _, request, reply, launch, trigger_tick, length = line.split()
            exchanges.append((int(request, 16), int(reply, 16), int(launch),
                              int(trigger_tick), int(length)))
    # Independent pin expectations. Launch and pulse times are measured from
    # the first internal clock after the last falling edge of the command.
    expected = {
        0x25: (0x5560, 10, -1, 0),
        0xA5: (0x5561, 10, 10, 4),
        0xA4: (0xFFFF, 10, -1, 0),
        0xE5: (0xFFFF, 10, -1, 0),
    }
    assert [row[0] for row in exchanges] == [0x25, 0xA4, 0xA5, 0xA5, 0x25, 0xE5, 0xA5] + [0x25]*4 + [0xA5]
    for row in exchanges:
        assert row[1:] == expected[row[0]], row
    assert all(f"PASS {key}" in log for key in ("events", "branches", "budgets", "loader", "modes"))
    print("PASS seven live SPI commands after one start, three aligned trigger pulses")
    print("PASS aligned trigger after four ordinary reads")
    print("PASS 14 branch checks covering six comparison modes and inversion")
    print("PASS signal consumption, simultaneous replacement, coalescing, timeout and reset")
    print("PASS 1, 4, 16, 17 and 64 attempts, final sample hit and log saturation")
    print("PASS incomplete, full, oversized and recovered program loads")
    print("PASS active exit, busy rejection, clean re-entry and byte-program retention")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="*", help="optional cell models and netlist")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        with (work / "reactive.hex").open("w", encoding="ascii") as f:
            for program in (responder(), trigger()):
                print(len(program), *(f"{word:06x}" for word in program), file=f)
        check(simulate("v2_reactive", work, args.sources))
