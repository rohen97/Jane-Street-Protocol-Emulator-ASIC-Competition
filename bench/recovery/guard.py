"""Compare sampled data, parity launch and CS release with a clocked PIO slave."""
from collections import deque
import csv
from pathlib import Path
import sys

from adafruit_pioasm import Program
from pioemu import State, emulate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "test"))
from v2_guard import run, programs


def observe(program, trace):
    def gpio(clock: int):
        return trace.pins[clock-2] if clock >= 2 else 1

    count = trace.every-1
    state = State(transmit_fifo=deque([count, (0x5560 << 16) | count]))
    outputs = []
    for before, after in emulate(
        list(program.assembled), initial_state=state, input_source=gpio,
        set_base=3, set_count=2, out_base=3, out_count=1, shift_osr_right=False,
        wrap_target=program.pio_kwargs["wrap_target"], wrap_top=program.pio_kwargs["wrap"],
        stop_when=lambda _, s: s.clock >= len(trace.pins),
    ):
        outputs.extend([(after.pin_values & after.pin_directions, after.pin_directions)]
                       * (after.clock-before.clock))
    for sample, bit in trace.samples:
        pins, oe = outputs[sample-1]
        assert oe & 8 and (pins >> 3) & 1 == bit, (trace.name, sample, pins, oe)
    pulse = [t for t, (pins, _) in enumerate(outputs) if pins & 16]
    assert pulse == [edge+d for edge in trace.pulses for d in range(5, 9)], pulse[:10]
    for rise in trace.releases:
        assert outputs[rise-1][1] & 8
        release = next((t for t in range(26) if not outputs[rise+t][1] & 8), None)
        assert release == (None if trace.abort else 3), (trace.name, release)
    return "held_26+" if trace.abort else 3


if __name__ == "__main__":
    program = Program((HERE/"clocked.pio").read_text())
    print("PIO responder words", len(program.assembled), "ASIC banks",
          *map(len, programs(guarded=True)), file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "frames_started", "bits_checked_each", "faults",
                     "asic_parity_offset", "pio_parity_offset", "asic_release_edges",
                     "pio_release_ticks"])
    for case in run():
        delay = observe(program, case)
        writer.writerow([case.name, len(case.releases), len(case.samples), len(case.pulses),
                         8 if case.pulses else "", 5 if case.pulses else "", 0, delay])
