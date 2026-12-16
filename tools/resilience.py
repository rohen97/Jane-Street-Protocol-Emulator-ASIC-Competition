"""V3 mode-0 fixture and chronological decoder for C7-indexed lane records."""
from argparse import ArgumentParser
from dataclasses import dataclass
from assemble_v2 import assemble, host_bytes


@dataclass(frozen=True)
class Scenario:
    every: int = 2
    skew: int = 0
    parity_fault: bool = False
    post: int = 3

    def images(self):
        if not 2 <= self.every <= 255 or not 0 <= self.skew <= 4096:
            raise ValueError("every 2..255, skew 0..4096")
        # Both templates have bit 1 low. Delay a transition to a correct
        # parity bit (5565), or deliberately invert the even word 5560.
        template = 0x5560 if self.parity_fault else 0x5565
        hold = f"DRIVE 8 0 {self.skew}" if self.skew else ""
        sensor = assemble(f"""
            WINDOW {self.post}
            AUTO select
            FRAMES {self.every}
        select: WAIT 1 0 4096
            MARK 0x10
            COUNT 8
        command: WAIT 3 2 4096
            WAIT 3 0 4096
            NEXT command
            LOAD {template}
            COUNT 15
        data: OUT 8 0 3 1
            WAIT 3 2 4096
            WAIT 3 0 4096
            NEXT data
            ADVANCE clean
            {hold}
            SIGNAL
            FRAMES {self.every}
            TRIP 0xa1
            DRIVE 8 8 1
            JUMP finish
        clean: DRIVE 8 {0 if self.parity_fault else 8} 1
        finish: WAIT 3 2 4096
            WAIT 1 1 4096
            DRIVE 0 0 1
            MARK 0x11
            JUMP select
        """)
        observer = assemble("""
            WINDOW 2
        arm: AWAIT 1048576
            TRIP 0xb1
            DRIVE 1 1 4
            DRIVE 0 0 1
            WAIT 2 2 4096
            WAIT 2 0 4096
            MARK 0xb2
            WAIT 2 2 4096
            MARK 0xb3
            JUMP arm
        """)
        return sensor, observer


def chronological(slots, flags, cursor):
    """Decode stopped lane only. Overwriting begins at the oldest slot."""
    count = flags & 31
    tail = cursor & 15
    if count > 16 or len(slots) != count or (count < 16 and tail != count):
        raise ValueError("inconsistent readback")
    return slots[tail:] + slots[:tail] if count == 16 else slots


def describe(tag, payload):
    if tag == 0xfd:
        return f"interruption pc={(payload >> 8) & 63} loop={payload & 255}"
    return {0x10: "selected", 0x11: "finished", 0xa1: "injection",
            0xb1: "trigger", 0xb2: "next select", 0xb3: "next release",
            0xfe: "terminal timeout", 0xff: "retry timeout"}.get(tag, "user mark")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--every", type=int, default=2)
    parser.add_argument("--skew", type=int, default=0)
    parser.add_argument("--post", type=int, default=3)
    parser.add_argument("--parity-fault", action="store_true")
    args = parser.parse_args()
    print(host_bytes(*Scenario(**vars(args)).images()).hex(" "))
