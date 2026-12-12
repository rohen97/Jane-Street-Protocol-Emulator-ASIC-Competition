"""Generate compact assembly for a UART byte or LIN commander header."""
import argparse
from itertools import groupby


def uart_bits(value):
    return [0, *((value >> bit) & 1 for bit in range(8)), 1]


def frame_source(protocol, value, clocks):
    if clocks < 1:
        raise ValueError("clocks per bit must be positive")
    if protocol in ("lin", "lin-sync", "lin-pid"):
        if not 0 <= value <= 59:
            raise ValueError("use a signal-carrying LIN identifier from 0 to 59")
        bits = [(value >> bit) & 1 for bit in range(6)]
        p0 = bits[0] ^ bits[1] ^ bits[2] ^ bits[4]
        p1 = 1 ^ bits[1] ^ bits[3] ^ bits[4] ^ bits[5]
        pid = value | (p0 << 6) | (p1 << 7)
        sync = [0] * 13 + [1] + uart_bits(0x55)
        waveform = {"lin": sync + uart_bits(pid), "lin-sync": sync,
                    "lin-pid": uart_bits(pid)}[protocol]
    elif protocol == "uart" and 0 <= value <= 255:
        waveform = uart_bits(value)
    else:
        raise ValueError("expected uart and a byte or lin and a signal identifier")

    # The final HIGH can be supplied by HALT. The host must hold idle through
    # the rest of the frame, including the stop bit, before starting again.
    runs = [(level, len(list(group)) * clocks) for level, group in groupby(waveform)]
    lines = []
    for level, duration in runs[:-1]:
        op = "HIGH" if level else "LOW"
        while duration:
            count = min(duration, 64)
            if len(lines) == 15:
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
