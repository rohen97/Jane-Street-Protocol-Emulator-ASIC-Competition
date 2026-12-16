"""Compile a separate V3 fixture for two set/reset pairs and four fine-delay codes."""
from argparse import ArgumentParser
from assemble_v2 import assemble, host_bytes


def configuration(codes):
    """Shared D9..D0, active-low latch controls at Q10..Q13, MSB first."""
    if len(codes) != 4 or any(not 0 <= n < 1024 for n in codes):
        raise ValueError("four ten-bit codes are required")
    for lane, code in enumerate(codes):
        # Stage the word, open a single latch, lock it with data unchanged.
        for locks in (15, 15 ^ (1 << lane), 15):
            yield code | (locks << 10)


def streams(codes, width=4):
    if not 2 <= width <= 4094:
        raise ValueError("coarse reset separation must be 2..4094 clocks")
    for value in configuration(codes):
        b = assemble(f"""
            LOAD {value}
            COUNT 16
        shift: OUT 13 0 0 5
            UPDATE 4 4 9 5
            NEXT shift
            DRIVE 13 0 5
            DRIVE 13 8 5
            DRIVE 13 0 5
            STOP
        """)
        yield host_bytes([], b)
    # A0/A2 start both channels. A1/A3 supply reset strobes.
    a = assemble(f"""
        DRIVE 15 0 8
        DRIVE 15 5 1
        DRIVE 15 0 {width-1}
        DRIVE 15 10 1
        DRIVE 15 0 3
        STOP
    """)
    yield host_bytes(a, [])


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("codes", type=int, nargs=4, metavar="CODE")
    p.add_argument("--width", type=int, default=4)
    args = p.parse_args()
    for stream in streams(args.codes, args.width):
        print(stream.hex(" "))
