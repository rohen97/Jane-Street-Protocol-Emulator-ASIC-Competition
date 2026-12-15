"""Check retries from measured pin edges, with one host start per scenario."""
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile

from adafruit_pioasm import Program
from pioemu import State, emulate

from run import HERE, PERIOD_NS, Observation, PinTrace, compile_verilog, run_probe

ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble


@dataclass(frozen=True, slots=True)
class Schedule:
    """Independent expected timing for a pair of four-byte and nine-word programs."""
    name: str
    assembly: str
    pio: str
    guard_clocks: int
    asic_period_ns: int
    pio_period_ns: int


SCHEDULES = (
    Schedule("baseline", "retry.asm", "success_only.pio", 15, 840, 840),
    Schedule("short_gap", "fast_retry.asm", "fast_retry.pio", 12, 720, 760),
)
# Sweep the first and fourth requests and a long outage at all decision phases.
REPLIES = ((20, 3), (60, 4), (100, 5))
ATTEMPTS = (1, 4, 64)
MIN_HIGH_NS = 500


def pio_attempts(program: Program, reply_on: int, arrival: int = 20, *, push_bits: int = 3):
    selects, releases, reports = [], [], []

    def gpio(cycle: int) -> int:
        # Same two input clock stages as the one-shot model.
        sampled_at = (cycle - 2) * PERIOD_NS
        if len(selects) < reply_on:
            return 0
        asserted = sampled_at >= selects[reply_on - 1] + arrival
        active = len(releases) < reply_on or sampled_at < releases[reply_on - 1]
        return int(asserted and active) << 1

    for before, after in emulate(
        list(program.assembled), initial_state=State(pin_values=1, pin_directions=1),
        input_source=gpio, jmp_pin=1, side_set_count=1, side_set_base=0,
        wrap_target=program.pio_kwargs["wrap_target"], wrap_top=program.pio_kwargs["wrap"],
        shift_isr_right=False, auto_push=True, push_threshold=push_bits,
        stop_when=lambda _, state: state.clock >= max(101, reply_on * 21 + 10),
    ):
        now = before.clock * PERIOD_NS
        if (before.pin_values ^ after.pin_values) & 1:
            if after.pin_values & 1:
                releases.append(now)
            else:
                selects.append(now)
        if len(after.receive_fifo) > len(before.receive_fifo):
            reports.append(("match" if after.pin_values & 1 else "timeout",
                            after.receive_fifo[-1]))
    # Exclude setup before the first falling edge, as in the ASIC trace.
    origin = selects[0]
    return PinTrace(tuple(t - origin for t in selects), tuple(t - origin for t in releases)), reports


def check_edges(trace: PinTrace, attempt: int, sample: int, period: int, miss_ns: int,
                *, release_on_last_test: bool = False):
    expected = tuple(i * period for i in range(attempt))
    assert trace.selects == expected, trace
    assert trace.releases[:-1] == tuple(t + miss_ns for t in expected[:-1]), trace
    hold = 0 if release_on_last_test and sample == 5 else 1
    assert trace.releases[-1] == expected[-1] + (sample + hold) * PERIOD_NS, trace
    for release, select in zip(trace.releases, trace.selects[1:]):
        assert select - release >= MIN_HIGH_NS, trace


def check_pio_diagnostic():
    """Match the late probe's information, including the fourth (late) phase."""
    pio = Program((HERE / "diagnostic.pio").read_text())
    assert len(pio.assembled) == 15
    seen = set()
    for attempt in range(1, 65):
        for arrival, sample in (*REPLIES, (140, 6)):
            trace, reports = pio_attempts(pio, attempt, arrival, push_bits=8)
            check_edges(trace, attempt, sample, 800, 280)
            assert len(reports) == 1 and reports[0][0] == "match", reports
            word = reports[0][1]
            assert (64 - (word >> 2), 3 + (word & 3)) == (attempt, sample), reports
            seen.add(word)
    assert seen == set(range(256))
    print("PASS PIO diagnostic, 30 bytes, 256 distinct reports at 800 ns per miss")


def check_early_release():
    """Can PIO close the gap if release on the final test is acceptable?"""
    pio = Program((HERE / "early_release.pio").read_text())
    assert len(pio.assembled) == 9
    for attempt in range(1, 65):
        for arrival, sample in REPLIES:
            trace, reports = pio_attempts(pio, attempt, arrival)
            check_edges(trace, attempt, sample, 720, 200, release_on_last_test=True)
            assert reports == [("match", sample)], reports
            if attempt in (4, 64):
                print(f"PIO early release, attempt {attempt}, reply {arrival} ns, "
                      f"finish {trace.releases[-1]} ns")
    print("PASS PIO release on final test across 64 positions and three phases")


def check_controls(executables):
    for name, exe in executables.items():
        for attempt, expected in [(1, Observation(True, 3, 120, 160)),
                                  (4, Observation(False, 5, 200, None))]:
            result = run_probe(exe, 20, attempt)
            assert result.requests == 1 and result.observation == expected, (name, result)
    probe = Program((HERE / "probe.pio").read_text())
    assert pio_attempts(probe, 1) == (PinTrace((0,), (160,)), [("match", 3)])
    assert pio_attempts(probe, 4) == (PinTrace((0,), ()), [("timeout", 5)])
    full = Program((HERE / "retry.pio").read_text())
    trace, reports = pio_attempts(full, 4)
    assert len(full.assembled) == 11
    assert reports == [("timeout", 5)] * 3 + [("match", 3)]
    check_edges(trace, 4, 3, 840, 280)
    print("PASS halt after one miss and 22-byte PIO reporting all four attempts")


def check_short_guard(executables, work: Path):
    """One fewer high clock leaves only 480 ns between attempts at 25 MHz."""
    image = assemble("HIGH 11\nLOW 1\nWAIT_HIGH 5\nHALT")
    path = work / "invalid_gap.hex"
    path.write_text(image.hex("\n") + "\n", encoding="ascii")
    for name, exe in executables.items():
        try:
            run_probe(exe, 20, 4, path)
        except RuntimeError as error:
            if "CSn high for less than 500 ns" not in str(error):
                raise
        else:
            raise AssertionError(f"{name} accepted a 480 ns gap")
    print("PASS rejected a deliberately too-short 480 ns idle interval")


def compare(schedule: Schedule, executables, work: Path, attempts=ATTEMPTS, replies=REPLIES):
    image = assemble((ROOT / "examples" / schedule.assembly).read_text())
    assert len(image) == 4
    image_path = work / schedule.assembly
    image_path.write_text(image.hex("\n") + "\n", encoding="ascii")
    pio = Program((HERE / schedule.pio).read_text())
    assert len(pio.assembled) == 9
    for attempt in attempts:
        for arrival, sample in replies:
            for name, exe in executables.items():
                result = run_probe(exe, arrival, attempt, image_path)
                trace = result.trace
                assert result.requests == attempt
                check_edges(trace, attempt, sample, schedule.asic_period_ns, 200)
                ready = trace.selects[-1] + sample * PERIOD_NS
                stamp = (schedule.guard_clocks + ready // PERIOD_NS) % 256
                expected = Observation(True, stamp, ready, trace.releases[0])
                assert result.observation == expected, (name, result)
                yield row(schedule.name, name, trace, arrival, sample, result.observation.ready_ns)

            trace, reports = pio_attempts(pio, attempt, arrival)
            check_edges(trace, attempt, sample, schedule.pio_period_ns, 240)
            assert reports == [("match", sample)], reports
            yield row(schedule.name, "pio", trace, arrival, sample, None)
    print(f"PASS {schedule.name} on {len(attempts)} request positions and {len(replies)} reply phases")


def row(schedule, engine, trace, arrival, sample, capture):
    gap = trace.selects[1] - trace.releases[0] if len(trace.selects) > 1 else None
    reply = trace.selects[-1] + arrival
    return (schedule, engine, len(trace.selects), arrival, sample, gap, trace.selects[-1],
            capture, trace.releases[-1], trace.releases[-1] - reply)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("models", type=Path, nargs="+")
    parser.add_argument("--retry-gates", action="store_true",
                        help="include retry tests on a netlist supporting command 0x30")
    parser.add_argument("--csv", type=Path, help="write checked pin measurements")
    parser.add_argument("--sweep", action="store_true", help="optimized programs, requests 1 through 64, 20 ns reply")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        executables = {"rtl": work / "rtl", "gates": work / "gates"}
        compile_verilog(executables["rtl"], [ROOT / "src/project.v"])
        compile_verilog(executables["gates"], [*args.models, args.netlist])
        check_controls(executables)
        if not args.retry_gates:
            del executables["gates"]
        check_short_guard(executables, work)
        if args.sweep:
            check_pio_diagnostic()
            check_early_release()
            optimized = next(s for s in SCHEDULES if s.name == "short_gap")
            rows = list(compare(optimized, executables, work, range(1, 65), ((20, 3),)))
        else:
            rows = [result for schedule in SCHEDULES for result in compare(schedule, executables, work)]
    if args.csv:
        with args.csv.open("w", encoding="ascii", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["schedule", "engine", "attempt", "reply_delay_ns", "sample",
                             "idle_ns", "last_select_ns", "asic_capture_ns", "final_release_ns",
                             "reply_to_release_ns"])
            writer.writerows(rows)


if __name__ == "__main__":
    main()
