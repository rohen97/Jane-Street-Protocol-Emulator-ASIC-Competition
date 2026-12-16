"""Two-pass assembler and synchronous host interface for the dual pin engine."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import re

# (field, bit position, bit width). Durations and attempts count from one.
FIELDS = {
    "mask": (16, 4), "levels": (12, 4), "pin": (10, 2), "keep": (8, 4),
    "duration": (0, 12), "transfer": (0, 10), "hold": (0, 8),
    "window": (0, 20), "attempts": (0, 6), "drain": (0, 4),
    "post": (0, 4), "word": (0, 16), "count": (0, 8), "tag": (0, 8),
    "mode": (16, 3), "value": (5, 8), "target": (0, 5),
}
ONE_BASED = {"duration", "transfer", "hold", "window", "attempts"}
MODES = {"byte": 0, "bit0": 1, "address": 2, "bit7": 3, "bits01": 5}
OPS = {
    "STOP": (0, ()),
    "DRIVE": (0x100000, ("mask", "levels", "duration")),
    "WAIT": (0x200000, ("mask", "levels", "duration")),
    "RETRY": (0x300000, ("mask", "levels", "duration")),
    "LOAD": (0x400000, ("word",)),
    "OUT": (0x500000, ("mask", "levels", "pin", "transfer")),
    "IN": (0x600000, ("mask", "levels", "pin", "transfer")),
    "AUTO": (0xE60000, ("target",)),
    "WINDOW": (0xE20000, ("post",)),
    "TRIP": (0x900100, ("tag",)),
    "GUARD": (0xE40000, ()),
    "FRAMES": (0x700100, ("count",)),
    "ADVANCE": (0x800100, ("target",)),
    "COUNT": (0x700000, ("count",)),
    "NEXT": (0x800000, ("target",)),
    "MARK": (0x900000, ("tag",)),
    "CAPTURE": (0xA00000, ("pin",)),
    "BEQ": (0xB00000, ("mode", "value", "target")),
    "BNE": (0xB80000, ("mode", "value", "target")),
    "JUMP": (0xB40000, ("target",)),
    "SIGNAL": (0xC00000, ()),
    "AWAIT": (0xD00000, ("window",)),
    "DRAIN": (0xE00000, ("drain",)),
    "LIMIT": (0xE80000, ("attempts",)),
    "UPDATE": (0xF00000, ("mask", "levels", "keep", "hold")),
}


def _field(name: str, token: str, labels: dict[str, int], length: int) -> int:
    shift, bits = FIELDS[name]
    if name == "mode":
        if token.lower() not in MODES:
            raise ValueError(f"expected a comparison in {', '.join(MODES)}")
        value = MODES[token.lower()]
    elif name == "target" and token in labels:
        value = labels[token]
    else:
        value = int(token, 0)
    if name in ONE_BASED:
        value -= 1
    if not 0 <= value < 1 << bits or (name == "count" and value == 0):
        raise ValueError(f"{name} out of range: {token}")
    if name == "target" and value >= length:
        raise ValueError(f"target outside this image: {token}")
    return value << shift


def assemble(source: str) -> list[int]:
    """Resolve lane-local labels. An empty file disables a lane."""
    labels, lines = {}, []
    for line, raw in enumerate(source.splitlines(), 1):
        text = raw.partition("#")[0].strip()
        if ":" in text:
            label, text = text.split(":", 1)
            if not re.fullmatch(r"[A-Za-z_]\w*", label) or label in labels:
                raise ValueError(f"line {line}: bad or duplicate label {label!r}")
            labels[label] = len(lines)
        if parts := text.split():
            lines.append((line, parts[0].upper(), parts[1:]))
    if len(lines) > 32:
        raise ValueError(f"{len(lines)} words exceed the 32-word bank")
    words = []
    for line, op, tokens in lines:
        if op not in OPS:
            raise ValueError(f"line {line}: unknown instruction {op}")
        word, fields = OPS[op]
        if len(tokens) != len(fields):
            raise ValueError(f"line {line}: expected {op} {' '.join(fields)}")
        try:
            for field, token in zip(fields, tokens):
                word |= _field(field, token, labels, len(lines))
        except ValueError as exc:
            raise ValueError(f"line {line}: {exc}") from exc
        words.append(word)
    return words


def host_bytes(a: list[int], b: list[int]) -> bytes:
    """Enter from idle byte mode, replace both banks, start once and idle."""
    commands = bytearray([0x4E])
    for index, words in enumerate((a, b)):
        if len(words) > 32:
            raise ValueError("bank overflow")
        commands.append(0x40 + index)
        for word in words:
            if not 0 <= word < 1 << 24:
                raise ValueError("expected a 24-bit word")
            commands.extend(0x50 | ((word >> shift) & 15) for shift in range(20, -1, -4))
    commands.extend((0x4A, 0))
    return bytes(commands)


@dataclass(frozen=True)
class Record:
    payload: int
    tag: int
    tick: int

    @classmethod
    def read(cls, data: bytes):
        """Decode UO bytes for C0..C4, after selecting a valid record."""
        if len(data) != 5:
            raise ValueError("a record needs five bytes")
        return cls(int.from_bytes(data[:2], "little"), data[2], int.from_bytes(data[3:], "little"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane_a", type=Path)
    parser.add_argument("lane_b", type=Path, nargs="?")
    parser.add_argument("--host", action="store_true", help="print one UI byte per clock")
    args = parser.parse_args()
    if args.lane_b and not args.host:
        parser.error("use --host for two banks")
    try:
        a = assemble(args.lane_a.read_text(encoding="utf-8"))
        b = assemble(args.lane_b.read_text(encoding="utf-8")) if args.lane_b else []
        for value in host_bytes(a, b) if args.host else a:
            print(f"{value:02x}" if args.host else f"{value:06x}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
