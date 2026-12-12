"""Generate compact assembly for a UART byte or LIN commander header."""
import argparse
from itertools import groupby

if __package__:
    from .assemble import MAX_CLOCKS, PROGRAM_BYTES
else:
    from assemble import MAX_CLOCKS, PROGRAM_BYTES


def uart_bits(value: int) -> tuple[int, ...]:
    return (0, *((value >> bit) & 1 for bit in range(8)), 1)


LIN_SYNC = (0,) * 13 + (1,) + uart_bits(0x55)


def frame_bits(protocol: str, value: int) -> tuple[int, ...]:
    if protocol == "uart" and 0 <= value <= 255:
        return uart_bits(value)
    if protocol not in ("lin", "lin-sync", "lin-pid"):
        raise ValueError("expected uart and a byte or lin and a signal identifier")
    if not 0 <= value <= 59:
        raise ValueError("use a signal-carrying LIN identifier from 0 to 59")
    if protocol == "lin-sync":
        return LIN_SYNC

    bits = [(value >> bit) & 1 for bit in range(6)]
    p0 = bits[0] ^ bits[1] ^ bits[2] ^ bits[4]
    p1 = 1 ^ bits[1] ^ bits[3] ^ bits[4] ^ bits[5]
    pid = uart_bits(value | (p0 << 6) | (p1 << 7))
    return pid if protocol == "lin-pid" else LIN_SYNC + pid


def frame_source(protocol: str, value: int, clocks: int) -> str:
    if clocks < 1:
        raise ValueError("clocks per bit must be positive")
    waveform = frame_bits(protocol, value)
    # HALT supplies the last high run. The host must keep the line idle
    # through all trailing high bits, including the stop bit.
    end = len(waveform)
    while end and waveform[end - 1]:
        end -= 1
    lines = []
    for level, group in groupby(waveform[:end]):
        duration = sum(1 for _ in group) * clocks
        op = "HIGH" if level else "LOW"
        while duration:
            count = min(duration, MAX_CLOCKS)
            if len(lines) == PROGRAM_BYTES - 1:
                raise ValueError("waveform exceeds the 16-byte store including HALT")
            lines.append(f"{op} {count}")
            duration -= count
    lines.append("HALT")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("protocol", choices=["uart", "lin", "lin-sync", "lin-pid"])
    parser.add_argument("value", type=lambda text: int(text, 0))
    parser.add_argument("--clocks", type=int, default=4, help="clocks per bit")
    args = parser.parse_args()
    try:
        print(frame_source(args.protocol, args.value, args.clocks), end="")
    except ValueError as error:
        parser.error(str(error))
