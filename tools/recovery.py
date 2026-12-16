"""Compile an edge-driven mode-0 responder or reproduce the original V2 fixture."""
import argparse
from assemble_v2 import assemble, host_bytes


def programs(every=100, *, guarded=True):
    if not 2 <= every <= 255:
        raise ValueError("choose 2..255 so the next reply is clean")
    # Count frames, so unroll the data bits. CS falls at t=0, visible at t=2.
    # Leave four ticks in the last data cell for NEXT and the fault path.
    bits = "OUT 8 0 3 50\n" * 14
    sensor = f"""
        COUNT {every}
    select: WAIT 1 0 4096
        LOAD 0x5560
        DRIVE 0 0 395
        WAIT 1 0 1
        {bits}
        OUT 8 0 3 46
        NEXT clean
        SIGNAL
        COUNT {every}
        MARK 0xa1
        DRIVE 8 8 1
        JUMP finish
    clean: DRIVE 8 0 1
    finish: WAIT 1 1 4096
        DRIVE 0 0 1
        JUMP select
    """
    if guarded:
        # Pin 0 gates MISO even between system clocks. Every clock wait
        # also checks synchronized select, including the final sample.
        sensor = f"""
            GUARD
            FRAMES {every}
        select: WAIT 1 0 4096
            COUNT 8
        command: WAIT 3 2 4096
            WAIT 3 0 4096
            NEXT command
            LOAD 0x5560
            COUNT 15
        data: OUT 8 0 3 1
            WAIT 3 2 4096
            WAIT 3 0 4096
            NEXT data
            ADVANCE clean
            SIGNAL
            FRAMES {every}
            MARK 0xa1
            DRIVE 8 8 1
            JUMP finish
        clean: DRIVE 8 0 1
        finish: WAIT 3 2 4096
            WAIT 1 1 4096
            DRIVE 0 0 1
            JUMP select
        """
    # Mirror CS onto B1. Log only the fault and the next frame boundaries.
    witness = """
    arm: AWAIT 1048576
        MARK 0xb1
        DRIVE 1 1 4
        DRIVE 0 0 1
        WAIT 2 2 4096
        WAIT 2 0 4096
        MARK 0xb2
        WAIT 2 2 4096
        MARK 0xb3
        JUMP arm
    """
    return assemble(sensor), assemble(witness)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--every", type=int, default=100)
    parser.add_argument("--legacy", action="store_true", help="fixed-rate V2 layout")
    args = parser.parse_args()
    print(host_bytes(*programs(args.every, guarded=not args.legacy)).hex(" "))
