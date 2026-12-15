"""Find the fastest four-instruction retry loop with unambiguous timestamps."""
import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Probe:
    guard: int
    samples: int
    attempts: int

    @property
    def period(self) -> int:
        # Two synchronizer stages precede the first usable decision sample.
        return self.guard + 1 + (self.samples + 2)

    @property
    def deadline(self) -> int:
        return self.attempts * self.period + 1  # include HALT on the last hit

    def source(self) -> str:
        return f"HIGH {self.guard}\nLOW 1\nWAIT_HIGH {self.samples + 2}\nHALT\n"

    def table(self) -> dict[int, tuple[int, int]]:
        """Map each stamp to the attempt and decision sample at the deadline."""
        result = {}
        for attempt in range(1, self.attempts + 1):
            select = self.guard + (attempt - 1) * self.period
            for sample in range(3, self.samples + 3):
                stamp = (select + sample) % 256
                if stamp in result:
                    raise ValueError(f"timestamp {stamp} repeats at attempt {attempt}")
                result[stamp] = (attempt, sample)
        return result


def plan(clock_hz: int, idle_ns: int, attempts: int, samples: int) -> Probe:
    """Search legal guard lengths in increasing order, using exact integer timing."""
    if clock_hz <= 0 or idle_ns < 0 or attempts < 1 or not 1 <= samples <= 62:
        raise ValueError("invalid clock, idle time, attempt count or sample count")
    if attempts * samples > 256:
        raise ValueError("more than 256 successful outcomes need more than one byte")
    for guard in range(1, 65):
        # On a miss the timeout edge itself contributes one high clock.
        if (guard + 1) * 1_000_000_000 < idle_ns * clock_hz:
            continue
        probe = Probe(guard, samples, attempts)
        try:
            probe.table()
        except ValueError:
            continue
        return probe
    raise ValueError("no collision-free guard fits this instruction and timing budget")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clock-hz", type=int, default=25_000_000)
    parser.add_argument("--idle-ns", type=int, default=500, help="minimum high interval between requests")
    parser.add_argument("--attempts", type=int, default=64)
    parser.add_argument("--samples", type=int, default=4, help="usable phases beginning at sample 3")
    parser.add_argument("--table", type=Path, help="write the host lookup for this exact program")
    args = parser.parse_args()
    try:
        probe = plan(args.clock_hz, args.idle_ns, args.attempts, args.samples)
        if args.table:
            entries = ["stamp,attempt,sample"] + [
                f"{stamp},{a},{s}" for stamp, (a, s) in sorted(probe.table().items())
            ]
            args.table.write_text("\n".join(entries) + "\n", encoding="ascii")
        print(f"# {probe.period} clocks per miss. Observe status 9 by edge {probe.deadline}.")
        print(probe.source(), end="")
    except (ValueError, OSError) as error:
        parser.error(str(error))
