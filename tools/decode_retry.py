"""Decode a successful diagnostic or late-probe run within 64 attempts."""
import argparse
from typing import NamedTuple


class Reply(NamedTuple):
    attempt: int
    sample: int


def decode(stamp: int, status: int, elapsed_edges: int, *, late: bool = False) -> Reply:
    """elapsed_edges counts execution clocks through the host's status observation."""
    if not 1 <= elapsed_edges <= 1281:
        raise ValueError("outside the 64-attempt observation window")
    if status != 0x9:
        raise ValueError("need halted, matched, select high (status nibble 9)")
    if not 0 <= stamp <= 255:
        raise ValueError("timestamp must be a byte")

    # Both programs take 20 clocks per miss. The late probe shifts one
    # clock from the guard to the observation window, allowing sample 6.
    guard = 13 if late else 14
    # Divide by four after removing the first possible match. Five has
    # multiplicative inverse 13 modulo 64, since 5*13 = 65.
    offset = (stamp - guard - 3) % 256
    group, phase = divmod(offset, 4)
    misses = (group * 13) % 64
    sample = phase + 3
    halt_edge = guard + 20 * misses + sample + 2  # zero-based stamp, then HALT
    if (phase == 3 and not late) or halt_edge > elapsed_edges:
        raise ValueError("impossible capture for this program and observation time")
    return Reply(misses + 1, sample)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timestamp", type=lambda value: int(value, 0))
    parser.add_argument("status", type=lambda value: int(value, 0), help="low status nibble")
    parser.add_argument("edges", type=int, help="clocks after start at status observation")
    parser.add_argument("--late", action="store_true", help="use only with late_probe.asm")
    args = parser.parse_args()
    try:
        attempt, sample = decode(args.timestamp, args.status, args.edges, late=args.late)
    except ValueError as error:
        parser.error(str(error))
    label = ""
    if args.late:
        label = " outside original window" if sample == 6 else " inside original window"
    print(f"attempt={attempt} timeouts={attempt - 1} sample={sample}{label}")
