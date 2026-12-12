"""Execute both programs and emit comparable, checked observations as CSV."""
import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile

from adafruit_pioasm import Program
from pioemu import State, emulate


HERE = Path(__file__).resolve().parent
PERIOD_NS = 40
# Test the three headline cases, the intermediate sample, and both sides of
# the physical sampling boundaries. Exact clock-edge coincidences are excluded.
CASES = {"on_time": 20, "final": 100, "silence": None, "middle": 60,
         "before_first_edge": 39, "after_first_edge": 41,
         "before_second_edge": 79, "after_second_edge": 81,
         "before_cutoff": 119, "after_cutoff": 121}


@dataclass(frozen=True, slots=True)
class Observation:
    """Times start at first select. release_ns is the first release, if any."""
    matched: bool
    stamp: int
    ready_ns: int
    release_ns: int | None


@dataclass(frozen=True, slots=True)
class PinTrace:
    """Ordered falling and rising edges of active-low chip select in ns."""
    selects: tuple[int, ...]
    releases: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ProbeResult:
    observation: Observation
    requests: int
    trace: PinTrace


def run_pio(program, arrival):
    selected_at = released_at = ready_at = stamp = None

    def gpio(cycle: int):
        # The emulator takes instruction-visible GPIO levels. Present the
        # peripheral pin as sampled two clk_sys edges earlier (divider 1).
        sampled_at = (cycle - 2) * PERIOD_NS
        high = (selected_at is not None and arrival is not None
                and sampled_at >= selected_at + arrival
                and (released_at is None or sampled_at < released_at))
        return int(high) << 1

    for before, after in emulate(
        list(program.assembled), initial_state=State(pin_values=1, pin_directions=1),
        input_source=gpio, jmp_pin=1, side_set_base=0, side_set_count=1,
        wrap_target=program.pio_kwargs["wrap_target"], wrap_top=program.pio_kwargs["wrap"],
        shift_isr_right=False, auto_push=True, push_threshold=3,
        stop_when=lambda _, state: state.clock >= 13,
    ):
        now = before.clock * PERIOD_NS
        if (before.pin_values ^ after.pin_values) & 1:
            if after.pin_values & 1:
                assert selected_at is not None and released_at is None
                released_at = now
            else:
                assert selected_at is None
                selected_at = now
        if len(after.receive_fifo) > len(before.receive_fifo):
            assert ready_at is None, "duplicate FIFO result"
            ready_at = now
            stamp = after.receive_fifo[-1]
        if ready_at is not None:
            assert bool(after.pin_values & 1) == (released_at is not None)

    assert selected_at == 0 and ready_at is not None and stamp is not None
    return Observation(released_at is not None, stamp, ready_at, released_at)


def compile_verilog(output, sources):
    subprocess.run(["iverilog", "-g2012", "-DFUNCTIONAL", "-DSIM", "-s", "probe_tb",
                    "-o", output, *sources, HERE / "probe_tb.v"], check=True)


def run_probe(executable: Path, arrival: int | None, reply_on: int = 1,
              retry_image: Path | None = None) -> ProbeResult:
    reply = -1 if arrival is None else arrival
    command = ["vvp", executable, f"+REPLY_NS={reply}", f"+REPLY_ON={reply_on}"]
    if retry_image is not None:
        command.extend(["+RETRY", f"+RETRY_HEX={retry_image.resolve()}"])
    result = subprocess.run(command, cwd=HERE, text=True, stdout=subprocess.PIPE, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stdout[-1000:])
    lines = result.stdout.splitlines()
    [line] = [row for row in lines if row.startswith("OBS ")]
    [requests] = [int(row.split()[1]) for row in lines if row.startswith("REQUESTS ")]
    match, stamp, ready, release = map(int, line.split()[1:])
    observation = Observation(bool(match), stamp, ready, None if release == -1 else release)
    selects, releases = [], []
    for row in lines:
        if row.startswith("EDGE "):
            _, when, level = row.split()
            (selects if level == "0" else releases).append(int(when))
    return ProbeResult(observation, requests, PinTrace(tuple(selects), tuple(releases)))


def check(obs, arrival):
    # Edges 1, 2, 3 sample the raw input. Edges 3, 4, 5 can act on it.
    matched = arrival is not None and arrival < 3 * PERIOD_NS
    stamp = (arrival + PERIOD_NS - 1) // PERIOD_NS + 2 if matched else 5
    assert (obs.matched, obs.stamp) == (matched, stamp), (arrival, obs)
    assert obs.release_ns == ((stamp + 1) * PERIOD_NS if matched else None), obs
    assert stamp * PERIOD_NS <= obs.ready_ns <= 12 * PERIOD_NS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netlist", type=Path, help="also replay the routed netlist")
    parser.add_argument("--trace", type=Path, help="replay a saved stress trace")
    parser.add_argument("--models", type=Path, nargs="+", help="PDK Verilog files in compile order")
    args = parser.parse_args()
    if bool(args.netlist) != bool(args.models):
        parser.error("supply --netlist and --models together")
    pio = Program((HERE / "probe.pio").read_text())
    image = bytes.fromhex((HERE / "probe.hex").read_text())
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "engine", "image_bytes", "sample_grid_ns", "reply_ns",
                     "verdict", "stamp_cycles", "result_ready_ns", "cs_release_ns",
                     "reply_to_release_ns"])
    with tempfile.TemporaryDirectory() as directory:
        rtl = Path(directory) / "rtl.vvp"
        compile_verilog(rtl, [HERE.parents[1] / "src/project.v"])
        if args.netlist:
            gates = Path(directory) / "gates.vvp"
            compile_verilog(gates, [*args.models, args.netlist])
        cases = CASES.items()
        if args.trace:
            trace = json.loads(args.trace.read_text())
            cases = enumerate(trace["reply_ns"])
        for case, arrival in cases:
            if args.trace:
                print(f"Checking trace index {case}, reply_ns={arrival}", file=sys.stderr)
            ref = run_probe(rtl, arrival).observation
            observations = [("asic_rtl", len(image), ref)]
            if args.netlist:
                routed = run_probe(gates, arrival).observation
                assert routed == ref, (case, routed, ref)
                observations.append(("asic_gates", len(image), routed))
            observations.append(("rp2040_pio", len(pio.assembled) * 2, run_pio(pio, arrival)))
            for engine, size, obs in observations:
                check(obs, arrival)
                latency = obs.release_ns - arrival if obs.matched else None
                writer.writerow([case, engine, size, PERIOD_NS, arrival,
                                 "match" if obs.matched else "timeout", obs.stamp,
                                 obs.ready_ns, obs.release_ns, latency])


if __name__ == "__main__":
    main()
