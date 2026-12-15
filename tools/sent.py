"""Generate or decode a five-data-nibble SENT fast-channel demonstration."""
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


def receive(*, calibrated: bool = False) -> str:
    """Inverted wire in, two-clock active-low read strobe out."""
    # At 640 ns/clock, a five-tick low lasts at most 37.5 clocks and
    # successive edges are at least 60 clocks apart. Skip 40 clocks.
    delay = 19 if calibrated else 2
    return f"WAIT_HIGH 64\nLOW 2\nHIGH {delay}\nHIGH {delay}\n" * 4


def calibrated_periods(gaps: Sequence[int]) -> list[int]:
    """Recover tick counts for an aligned frame at 3.2 to 4.8 us per tick."""
    # At 640 ns/clock sync spans 280..420 clocks, every other gap 60..203.
    # Only the sync interval needs an extra 256 after modular subtraction.
    sync = gaps[0] + 256
    if not 280 <= sync <= 420:
        raise ValueError("sync outside calibration range")
    periods = [56]
    for gap in gaps[1:]:
        clocks = gap * 56
        ticks = (clocks + sync // 2) // sync
        # Sampling can shift each measured interval by less than a clock.
        # For n ideal ticks, abs(56 * measured_gap - n * sync) < 56 + n.
        if not 12 <= ticks <= 27 or abs(clocks - ticks * sync) >= 56 + ticks:
            raise ValueError("invalid calibrated interval")
        periods.append(ticks)
    return periods


def decode(stamps: Sequence[int], *, calibrated: bool = False) -> Frame:
    """Read one aligned frame, from sync start to the next sync start inclusive."""
    if len(stamps) != 9 or any(not 0 <= s < 256 for s in stamps):
        raise ValueError("expected nine byte timestamps")
    periods = [(b - a) % 256 for a, b in zip(stamps, stamps[1:])]
    if calibrated:
        periods = calibrated_periods(periods)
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
    recorder = commands.add_parser("rx", help="emit the edge recorder program")
    rx = commands.add_parser("decode", help="check one aligned frame")
    rx.add_argument("stamps", nargs=9, type=number)
    for command in (recorder, rx):
        command.add_argument("--calibrated", action="store_true",
                             help="640 ns receiver clock, use retry mode 0x30")
    args = parser.parse_args()
    try:
        if args.mode == "decode":
            result = decode(args.stamps, calibrated=args.calibrated)
            print(f"status={result.status:X} payload=0x{result.payload:05X} crc={result.crc:X}")
        else:
            print(receive(calibrated=args.calibrated) if args.mode == "rx"
                  else transmit(args.payload, args.status), end="")
    except ValueError as error:
        parser.error(str(error))
