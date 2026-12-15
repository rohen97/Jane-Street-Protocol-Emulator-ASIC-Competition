"""Generate or decode the fixed-tick, five-data-nibble SENT demonstration."""
import argparse
from typing import NamedTuple, Sequence


class Frame(NamedTuple):
    status: int
    payload: int
    crc: int


def checksum(payload: int) -> int:
    """Recommended SENT CRC, MSB first. See Microchip DS70005145B, pp. 8, 10."""
    if not 0 <= payload < 1 << 20:
        raise ValueError("expected a 20-bit payload")
    # Divide the seeded payload followed by four zero bits by x^4+x^3+x^2+1.
    # The status nibble is outside CRC coverage.
    remainder = 5
    for shift in reversed(range(24)):
        bit = ((payload << 4) >> shift) & 1
        remainder = (remainder << 1) | bit
        if remainder & 0x10:
            remainder ^= 0x1D
    return remainder


def transmit(payload: int, status: int = 0) -> str:
    """Fill all 16 slots. Wrapping to address zero supplies the final falling edge."""
    if not 0 <= status < 16:
        raise ValueError("expected a four-bit status")
    crc = checksum(payload)
    digits = [(payload >> shift) & 15 for shift in range(16, -1, -4)]
    periods = [56] + [12 + n for n in (status, *digits, crc)]
    return "".join(f"LOW 5\nHIGH {period - 5}\n" for period in periods)


def receive() -> str:
    """Inverted wire in, two-clock active-low read strobe out."""
    # Skip the rest of each five-tick pulse. Re-arm before tick 12.
    return "WAIT_HIGH 64\nLOW 2\nHIGH 2\nHIGH 2\n" * 4


def decode(stamps: Sequence[int]) -> Frame:
    """Read one aligned frame, from sync start to the next sync start inclusive."""
    if len(stamps) != 9 or any(not 0 <= s < 256 for s in stamps):
        raise ValueError("expected nine byte timestamps")
    periods = [(b - a) % 256 for a, b in zip(stamps, stamps[1:])]
    if periods[0] != 56:
        raise ValueError("invalid sync interval")
    if any(not 12 <= p <= 27 for p in periods[1:]):
        raise ValueError("invalid nibble interval")
    status, *digits, crc = (p - 12 for p in periods[1:])
    payload = 0
    for digit in digits:
        payload = (payload << 4) | digit
    if checksum(payload) != crc:
        raise ValueError("CRC mismatch")
    return Frame(status, payload, crc)


def number(value: str) -> int:
    return int(value, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    tx = commands.add_parser("tx", help="emit a repeating sensor program")
    tx.add_argument("payload", type=number)
    tx.add_argument("--status", type=number, default=0)
    commands.add_parser("rx", help="emit the edge recorder program")
    rx = commands.add_parser("decode", help="check one aligned frame")
    rx.add_argument("stamps", nargs=9, type=number)
    args = parser.parse_args()
    try:
        if args.mode == "decode":
            result = decode(args.stamps)
            print(f"status={result.status:X} payload=0x{result.payload:05X} crc={result.crc:X}")
        else:
            print(receive() if args.mode == "rx" else transmit(args.payload, args.status), end="")
    except ValueError as error:
        parser.error(str(error))
