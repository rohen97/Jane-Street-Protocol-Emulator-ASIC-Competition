"""Assemble one-byte protocol engine instructions as a readmemh image."""
import argparse
from pathlib import Path


PROGRAM_BYTES = 16
MAX_CLOCKS = 64
OPCODES = {"LOW": 0x00, "HIGH": 0x40, "WAIT_HIGH": 0x80}


def assemble(source: str) -> bytes:
    """Validate one program and return a packed byte per instruction."""
    image = bytearray()
    for number, line in enumerate(source.splitlines(), 1):
        words = line.partition("#")[0].upper().split()
        if not words:
            continue
        if len(image) == PROGRAM_BYTES:
            raise ValueError(f"line {number}: program exceeds 16 bytes")
        if words == ["HALT"]:
            image.append(0xC0)
        elif (len(words) == 2 and words[0] in OPCODES
              and words[1].isascii() and words[1].isdecimal()):
            clocks = int(words[1])
            if not 1 <= clocks <= MAX_CLOCKS:
                raise ValueError(f"line {number}: count must be 1 through 64")
            image.append(OPCODES[words[0]] + clocks - 1)
        else:
            raise ValueError(f"line {number}: expected LOW n, HIGH n, WAIT_HIGH n, or HALT")
    if not image:
        raise ValueError("empty program")
    return bytes(image)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        image = assemble(args.source.read_text(encoding="utf-8"))
        args.output.write_text(image.hex("\n") + "\n", encoding="ascii")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{args.source}: {error}\n")
