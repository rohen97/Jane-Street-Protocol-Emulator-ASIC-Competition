"""Programs for a 50 MHz pin engine. Each returned integer is one 24-bit word."""

CS, CLK, MOSI, DO = 1, 2, 4, 8  # masks, in order of increasing pin number
HALT = 0
GUARD = 30  # 600 ns


def _unsigned(value: int, bits: int) -> int:
    if not isinstance(value, int) or not 0 <= value < 1 << bits:
        raise ValueError(f"expected an unsigned {bits}-bit integer")
    return value


def _action(op: int, mask: int, levels: int, clocks: int, pin: int = 0) -> int:
    """Bit transfers reserve the upper two duration bits for the pin number."""
    duration = _unsigned(clocks - 1, 10 if op in (5, 6) else 12)
    return (op << 20) | (mask << 16) | (levels << 12) | (pin << 10) | duration


def _drive(mask: int, levels: int, clocks: int = 1) -> int:
    return _action(1, mask, levels, clocks)


def _wait(mask: int, levels: int) -> int:
    return _action(2, mask, levels, 4096)


def _finish(mask: int, idle: int) -> list[int]:
    # Raise CS, mark completion on the next tick, keep driving idle for the
    # rest of the guard. HALT releases all four wires.
    return [_drive(mask, idle), 0x900002, _drive(mask, idle, GUARD - 2), HALT]


def _release_target() -> list[int]:
    return [_wait(CS, CS), _drive(0, 0), 0x900003, HALT]


def encoder_controller() -> list[int]:
    """Retry the presence test, then read D9 through even parity, MSB first."""
    outputs = CS | CLK
    program = [
        _drive(outputs, CS | CLK, GUARD),
        _drive(outputs, CLK),
        _action(3, DO, DO, 8),  # first guard instruction releases a missed request
        0x900001,
        0x700010,  # 16 bits
        _drive(outputs, CLK, 25),  # at least 500 ns before first falling edge
    ]
    loop = len(program)
    program += [
        _drive(outputs, 0, 50),
        _action(6, outputs, CLK, 49, pin=3),  # sample near end of high
        0x800000 | loop,  # accounts for clock 50 of the high half
    ]
    return program + _finish(outputs, CS | CLK)


def encoder_target(word: int, misses: int = 3) -> list[int]:
    """Ignore complete selections, then transmit the supplied raw SSI word."""
    program = [0x400000 | _unsigned(word, 16), _wait(CS, CS)]
    if _unsigned(misses, 8):
        program.append(0x700000 | misses)
        loop = len(program)
        program += [_wait(CS, 0), _wait(CS, CS), 0x800000 | loop]
    program += [
        0x700010,
        _wait(CS, 0),
        _drive(DO, DO),  # two-stage sync + WAIT decision + DRIVE = 80 ns
        _wait(CLK, 0),
        _drive(DO, 0),  # the initial falling edge latches the word
    ]
    loop = len(program)
    # First iteration sees CLK already low. Subsequent iterations must see
    # a new low before accepting the next high. No 17th clock is needed.
    program += [_wait(CLK, 0), _wait(CLK, CLK),
                _action(5, DO, 0, 1, pin=3), 0x800000 | loop]
    return program + _release_target()


def spi_controller(word: int, mode: int = 0) -> list[int]:
    """Full duplex at 1 MHz. Sample on the leading (CPHA=0) or trailing edge."""
    _unsigned(word, 8)
    idle = CLK if _unsigned(mode, 2) & 2 else 0
    active = CLK ^ idle
    outputs = CS | CLK | MOSI
    program = [_drive(outputs, CS | idle, GUARD)]
    setup, sample = (active, idle) if mode & 1 else (idle, active)
    if mode & 1:
        program.append(_drive(outputs, idle, 25))  # CS setup before launch
    for shift in reversed(range(8)):
        data = MOSI if word & (1 << shift) else 0
        # IN drives the same MOSI as both neighbors. Sample on the first
        # clock of this half-cycle, then hold the lines for 24 more clocks.
        program += [_drive(outputs, setup | data, 25),
                    _action(6, outputs, sample | data, 1, pin=3),
                    _drive(outputs, sample | data, 24)]
    if not mode & 1:
        program.append(_drive(outputs, idle | data, 25))  # final trailing edge
    return program + _finish(outputs, CS | idle)


def spi_target(word: int, mode: int = 0) -> list[int]:
    """Shift out the response and record MOSI without changing MISO on reads."""
    idle = CLK if _unsigned(mode, 2) & 2 else 0
    active = CLK ^ idle
    program = [0x400000 | (_unsigned(word, 8) << 8), 0x700008, _wait(CS, 0)]
    loop = len(program)
    send = _action(5, DO, 0, 1, pin=3)
    capture = 0xA00000 | (2 << 10)  # MOSI, no change to output or enable
    if mode & 1:
        program += [_wait(CLK, active), send, _wait(CLK, idle), capture]
    else:
        program += [send, _wait(CLK, active), capture, _wait(CLK, idle)]
    program.append(0x800000 | loop)
    return program + _release_target()


def uart_tx(byte: int) -> list[int]:
    """Pin 0, 8N1 at 50 MHz / 434 = 115207.37 baud (+0.0064%)."""
    _unsigned(byte, 8)
    bits = [0] + [(byte >> i) & 1 for i in range(8)] + [1]
    return [_drive(1, 1, GUARD)] + [_drive(1, bit, 434) for bit in bits] + [HALT]
