"""Replay the identical fixed-rate peer against the compiled PIO and V2 RTL."""
from collections import deque
import csv
from pathlib import Path
import sys

from adafruit_pioasm import Program
from pioemu import State, emulate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "test"))
from v2_recovery import run, programs


def pio(program, n, gap):
    # Append a retry only after observing odd parity in the returned bits.
    starts = [8 + 1226*i for i in range(n)]

    def gpio(clock: int):
        sample = clock - 2
        index = (sample - 8) // 1226
        if len(starts) > n and sample >= starts[-1]:
            index = n
        if index < 0 or index >= len(starts):
            return 1
        t = sample - starts[index]
        if not 0 <= t < 1200:
            return 1
        mosi = (0x25 >> (7-t//50)) & 1 if t < 400 else 0
        return (mosi << 2) | (int(t % 50 >= 25) << 1)

    state = State(transmit_fifo=deque([n-1, (0x5560 << 16) | (n-1)]))
    frame = reply = 0
    pulse = []
    end = starts[-1] + 1200 + (4104 if gap < 0 else gap + 1208)
    for before, after in emulate(
        list(program.assembled), initial_state=state, input_source=gpio,
        set_base=3, set_count=2, out_base=3, out_count=1, shift_osr_right=False,
        wrap_target=program.pio_kwargs["wrap_target"], wrap_top=program.pio_kwargs["wrap"],
        stop_when=lambda _, s: s.clock >= end,
    ):
        # State changes take effect on issue and hold throughout delay slots.
        if after.pin_values & after.pin_directions & 16:
            pulse.extend(range(before.clock, after.clock))
        if frame >= len(starts):
            continue
        sample = starts[frame] + 425
        for tick in range(before.clock, after.clock):
            t = tick - sample
            if 0 <= t <= 750 and t % 50 == 0:
                assert after.pin_directions & 8
                reply = (reply << 1) | ((after.pin_values >> 3) & 1)
                if t == 750:
                    if reply.bit_count() % 2 and gap >= 0:
                        starts.append(starts[frame] + 1200 + gap)
                    assert reply == (0x5561 if frame == n-1 else 0x5560), (frame, hex(reply))
                    frame += 1
                    reply = 0
    assert frame == n + int(gap >= 0) and not after.pin_directions
    assert pulse == list(range(starts[n-1]+1150, starts[n-1]+1154)), pulse
    return pulse[0], starts[n]-pulse[0] if gap >= 0 else -1


def observe(program, delay):
    # Replay the measured trigger and CS edges into a second state machine.
    # Start 8 ticks before the pulse. No feedback path to the responder.
    def gpio(clock: int):
        t = clock - 8 - 2
        selected = t < 50 or (delay >= 0 and delay <= t < delay + 1200)
        return int(not selected) | (int(0 <= t < 4) << 4)

    for _, state in emulate(
        list(program.assembled), initial_state=State(transmit_fifo=deque([2047])),
        input_source=gpio, jmp_pin=0, stop_when=lambda _, s: s.clock >= 4200,
    ):
        if state.receive_fifo:
            remaining = state.receive_fifo[0]
            if remaining == 0xffffffff:
                assert delay == -1
                return -1
            estimate = 51 + 2 * (2047 - remaining)
            assert delay <= estimate <= delay + 1, (delay, estimate)
            return estimate
    raise AssertionError("observer failed to report")


if __name__ == "__main__":
    program = Program((HERE / "sensor.pio").read_text())
    observer = Program((HERE / "observer.pio").read_text())
    assert len(program.assembled) + len(observer.assembled) <= 32
    print("PIO words", len(program.assembled), len(observer.assembled), "V2 words", *map(len, programs(guarded=False)), file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["fault_frame", "idle_ticks", "v2_trigger", "pio_trigger",
                     "v2_to_retry", "pio_to_retry", "pio_fifo_estimate", "retry_last_sample_from_trigger"])
    for n, gap, pulse, retry in run():
        other, delay = pio(program, n, gap)
        assert (pulse, retry) == (other, delay)
        writer.writerow([n, gap, pulse, other, retry, delay, observe(observer, delay), retry+1175 if retry>=0 else -1])
