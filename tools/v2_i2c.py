"""Generate one-byte, 7-bit I2C transactions for 50 MHz V2 pin engines."""
import argparse

if __package__:
    from .v2_programs import _action, _drive, _unsigned, _wait
else:
    from v2_programs import _action, _drive, _unsigned, _wait

SDA, SCL, BOTH = 1, 2, 3
OPEN_DRAIN = 0xE00000 | BOTH
CAPTURE_SDA = 0xA00000
COUNT_8 = 0x700008
HALT = 0
ACK_TAG, READ_TAG, TARGET_TAG = 0x21, 0x22, 0x23
HOLD = 18  # 360 ns between dropping SCL and changing controller data
HANDOFF_LIMIT = 20000  # 400 us
PHASE_GUARD = 1  # SCL can be released between engine clocks on any bit


def _address(value: int) -> int:
    if not 8 <= _unsigned(value, 7) <= 0x77:
        raise ValueError("use a non-reserved 7-bit I2C address")
    return value << 1


def _timing(khz: int) -> tuple[int, int]:
    # NXP UM10204 Table 11. At 400 kHz, a symmetric half-period would
    # violate the 1.3 us low minimum. Use 1.4 us low and a 1.1 us high
    # budget, then add a guard tick for asynchronous clock stretching.
    if khz == 100:
        return 250, 250
    if khz == 400:
        return 70, 55
    raise ValueError("select 100 or 400 kHz")


def _jump(mode: int, value: int, pc: int, *, invert: bool = False) -> int:
    return 0xB00000 | (invert << 19) | (mode << 16) | (value << 5) | _unsigned(pc, 5)


def _scl(level: int, duration: int) -> int:
    # Change the clock while preserving the data bit and its direction.
    return 0xF00000 | (SCL << 16) | (level << 12) | (SDA << 8) | _unsigned(duration - 1, 8)


def _start(khz: int, triggered: bool = False) -> list[int]:
    low, _ = _timing(khz)
    # A repeated START waits for A's trigger with both lines released.
    wait = (0xD00000 | (HANDOFF_LIMIT - 1)) if triggered else _wait(BOTH, BOTH)
    return [OPEN_DRAIN, wait, _drive(BOTH, BOTH, low)]


def _send_byte(low: int, high: int, loop: int, *, read: bool = False) -> list[int]:
    # SCL takes three clocks to return through the synchronizer. Subtract
    # those, the release instruction and NEXT from the nominal high time.
    # Add a guard on both data and ACK clocks. An address
    # NACK on a read also bypasses the one-cycle receive counter setup.
    ack_capture = high - 7 + PHASE_GUARD + int(read)
    return [
        _scl(0, HOLD), _action(5, BOTH, 0, low - HOLD, pin=0),
        _scl(SCL, 1), _wait(SCL, SCL), _scl(SCL, high - 5 + PHASE_GUARD), 0x800000 | loop,
        # Let the peer decide SDA on the ninth clock. Save the ACK bit.
        _scl(0, HOLD), _drive(BOTH, SDA, low - HOLD),
        _drive(BOTH, BOTH), _wait(SCL, SCL),
        _action(6, BOTH, BOTH, ack_capture, pin=0), 0x900000 | ACK_TAG,
    ]


def _stop(low: int, high: int) -> list[int]:
    # Drop SCL first. Then prepare SDA low, release SCL, wait for SCL
    # to rise in case the peer stretches it, and finally release SDA.
    return [
        _drive(BOTH, SDA, HOLD), _drive(BOTH, 0, low - HOLD),
        _drive(BOTH, SCL), _wait(SCL, SCL), _drive(BOTH, SCL, high - 4),
        _drive(BOTH, BOTH, low),
    ]


def controller_write(address: int, byte: int, khz: int = 400, *, handoff: bool = False) -> list[int]:
    """Write a byte. Optionally pass a successful register write to lane B."""
    low, high = _timing(khz)
    tx = (_address(address) << 8) | _unsigned(byte, 8)
    # Seed RX with idle SDA=1. Low two RX bits equal 10 after the first
    # ACK only. A second ACK produces 00. A NACK always leaves bit 0 set.
    code = _start(khz) + [0x400000 | tx, CAPTURE_SDA, _drive(BOTH, SCL, high)]
    count = len(code)
    code += [COUNT_8] + _send_byte(low, high, count + 1)
    code += [_jump(5, 2, count)]
    if handoff:
        # A NACK follows the normal STOP path. The waiting peer expires.
        code += [_jump(1, 1, len(code) + 6),
                 _drive(BOTH, SDA, low), _drive(BOTH, BOTH), _wait(BOTH, BOTH),
                 0xC00000, HALT]
    else:
        code += [_drive(BOTH, BOTH)]  # account for the skipped COUNT
    return code + _stop(low, high)


def controller_read(address: int, khz: int = 400, *, triggered: bool = False) -> list[int]:
    """Read one byte. RX contains the byte shifted left by one and a final NACK."""
    low, high = _timing(khz)
    tx = (_address(address) | 1) << 8
    code = _start(khz, triggered) + [0x400000 | tx, COUNT_8, _drive(BOTH, SCL, high)]
    code += _send_byte(low, high, len(code), read=True)
    # Nine pulses with SDA released receive eight bits and send NACK.
    # Jump to STOP on address NACK. Only a successful read gets tag 0x22.
    loop = len(code) + 2
    code += [_jump(1, 1, loop + 6), 0x700009,
             _drive(BOTH, SDA, low), _drive(BOTH, BOTH), _wait(SCL, SCL),
             _action(6, BOTH, BOTH, high - 5 + PHASE_GUARD, pin=0), 0x800000 | loop,
             0x900000 | READ_TAG]
    return code + _stop(low, high)


def register_read(address: int, register: int, khz: int = 400) -> tuple[list[int], list[int]]:
    """Two engines, one external bus. START, write pointer, repeated START, read."""
    return (controller_write(address, register, khz, handoff=True),
            controller_read(address, khz, triggered=True))


def target(address: int, reply: int, stretch: int = 0) -> list[int]:
    """Respond to one read OR write selected by the incoming address byte."""
    if not 0 <= stretch <= 4096:
        raise ValueError("stretch must be 0 through 4096 engine clocks")
    tx = _unsigned(reply, 8) << 8
    hold = _drive(BOTH, 0, stretch) if stretch else _drive(BOTH, SCL)
    up, down = _wait(SCL, SCL), _wait(SCL, 0)
    # Address mismatch branches to HALT. After a matching address, branch
    # on the incoming R/W bit without reloading or consulting the host.
    return [
        OPEN_DRAIN, 0x400000 | tx, _wait(BOTH, SCL), COUNT_8,
        down, up, CAPTURE_SDA, 0x800004,
        _jump(2, _address(address), 31, invert=True), down,
        hold, _drive(BOTH, SCL), up, down, COUNT_8, _jump(1, 1, 23),
        # Write path. Capture data, then acknowledge.
        _drive(BOTH, BOTH), up, CAPTURE_SDA, down, 0x800011,
        _drive(BOTH, SCL), _jump(4, 0, 28),
        # Read path. Shift out the answer, then release SDA.
        _action(5, BOTH, SCL, 1, pin=0), up, down, 0x800017, _drive(BOTH, BOTH),
        # Complete the ninth clock and release the bus.
        up, down, 0x900000 | TARGET_TAG, HALT,
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["write", "read", "pointer", "triggered-read", "target"])
    parser.add_argument("address", type=lambda x: int(x, 0))
    parser.add_argument("byte", type=lambda x: int(x, 0), nargs="?")
    parser.add_argument("--khz", type=int, choices=[100, 400], default=400)
    parser.add_argument("--stretch", type=int, default=0, help="target SCL hold in engine clocks")
    args = parser.parse_args()
    read = args.role in ("read", "triggered-read")
    if read != (args.byte is None):
        parser.error("give a byte only for write, pointer or target")
    if args.role != "target" and args.stretch:
        parser.error("stretch requires target")
    try:
        if args.role == "target":
            image = target(args.address, args.byte, args.stretch)
        elif read:
            image = controller_read(args.address, args.khz, triggered=args.role == "triggered-read")
        else:
            image = controller_write(args.address, args.byte, args.khz, handoff=args.role == "pointer")
    except ValueError as error:
        parser.error(str(error))
    print("\n".join(f"{word:06x}" for word in image))
