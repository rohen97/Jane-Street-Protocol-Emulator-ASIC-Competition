"""Decode the diagnostic.asm program's final match within its 64-attempt window."""
import argparse
from typing import NamedTuple


class Reply(NamedTuple):
    attempt: int
    sample: int


def decode(stamp: int, status: int, elapsed_edges: int) -> Reply:
    """elapsed_edges counts execution clocks through the host's status observation."""
    if not 1 <= elapsed_edges <= 1281:
        raise ValueError("outside the 64-attempt observation window")
    if status != 0x9:
        raise ValueError("need halted, matched, select high (status nibble 9)")
    if not 0 <= stamp <= 255:
        raise ValueError("timestamp must be a byte")

    # stamp = 14 + 20 * misses + sample (mod 256), sample in {3,4,5}.
    # Divide by four after removing the first possible match. Five has
    # multiplicative inverse 13 modulo 64, since 5*13 = 65.
    offset = (stamp - 17) % 256
    group, phase = divmod(offset, 4)
    misses = (group * 13) % 64
    sample = phase + 3
    halt_edge = 14 + 20 * misses + sample + 2  # zero-based stamp, then HALT
    if phase == 3 or halt_edge > elapsed_edges:
        raise ValueError("impossible capture for this program and observation time")
    return Reply(misses + 1, sample)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timestamp", type=lambda value: int(value, 0))
    parser.add_argument("status", type=lambda value: int(value, 0), help="low status nibble")
    parser.add_argument("edges", type=int, help="clocks after start at status observation")
    args = parser.parse_args()
    try:
        attempt, sample = decode(args.timestamp, args.status, args.edges)
    except ValueError as error:
        parser.error(str(error))
    print(f"attempt={attempt} timeouts={attempt - 1} sample={sample}")
