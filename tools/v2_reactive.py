"""Generate two V2 images for a live SPI request and a synchronized trigger."""
import argparse


def _byte_branch(command: int, target: int) -> int:
    return 0xB00000 | (command << 5) | target


def responder(read: int = 0x25, fault: int = 0xA5, word: int = 0x5560) -> list[int]:
    """Read a command, then shift out the selected word. MSB first in mode 0."""
    if not 0 <= read < 256 or not 0 <= fault < 256 or read == fault:
        raise ValueError("read and fault must be distinct bytes")
    if not 0 <= word < 65536 or word.bit_count() % 2:
        raise ValueError("the normal reply must have 16 bits with even parity")
    return [
        0x210FFF,                   #  0 wait for active-low CS on pin 0
        0x700008,                   #  1 count eight command bits
        0x222FFF,                   #  2 wait for CLK high on pin 1
        0xA00800,                   #  3 capture MOSI on pin 2
        0x220FFF,                   #  4 wait for CLK low
        0x800002,                   #  5 next bit
        _byte_branch(fault, 12),    #  6 select the error path from the live byte
        _byte_branch(read, 10),     #  7 select the normal path
        0x40FFFF,                   #  8 unknown command
        0xB4000F,                   #  9 jump to common send path
        0x400000 | word,            # 10 normal reading
        0xB4000F,                   # 11 jump to common send path
        0xC00000,                   # 12 signal the other engine
        0x100000,                   # 13 one clock to equalize the three paths
        0x400000 | (word ^ 1),      # 14 invert only the parity bit
        0x9000A1,                   # 15 log command history and time
        0x700010,                   # 16 count 16 response bits
        0x580C00,                   # 17 drive the next bit on MISO, pin 3
        0x222FFF,                   # 18 wait for CLK high
        0x220FFF,                   # 19 wait for CLK low
        0x800011,                   # 20 next bit
        0x211FFF,                   # 21 wait for CS high
        0x100000,                   # 22 release MISO
        0xB40000,                   # 23 wait for the next transaction
    ]


def trigger() -> list[int]:
    """Align a four-clock pulse with the launch of the first response bit."""
    return [
        0xDFFFFF,  # consume a signal within 1,048,576 clocks
        0x100000,  # delay one clock
        0x9000B1,  # log at the same time as the responder
        0x100000,  # delay one clock
        0x111003,  # drive pin 0 high for four clocks
        0x100000,  # release into an external pull-down
        0xB40000,  # wait again
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("responder", "trigger"))
    parser.add_argument("--read", type=lambda x: int(x, 0), default=0x25)
    parser.add_argument("--fault", type=lambda x: int(x, 0), default=0xA5)
    parser.add_argument("--word", type=lambda x: int(x, 0), default=0x5560)
    args = parser.parse_args()
    try:
        program = responder(args.read, args.fault, args.word) if args.role == "responder" else trigger()
    except ValueError as error:
        parser.error(str(error))
    for instruction in program:
        print(f"{instruction:06x}")
