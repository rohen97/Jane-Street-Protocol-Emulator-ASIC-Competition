"""One-cycle command strobes; synchronous loader shares uio with the trigger."""
import cocotb
from cocotb.triggers import Timer

async def tick(d):
    d.clk.value=0
    await Timer(10, unit="ns")
    d.clk.value=1
    await Timer(10, unit="ns")

async def load(d, words):
    for addr, word in enumerate(words):
        d.ui_in.value=16+addr
        d.uio_in.value=word
        await tick(d)
    d.uio_in.value=0
    d.ui_in.value=32
    await tick(d)
    d.ui_in.value=0

@cocotb.test()
async def verify(d):
    d.ena.value=1
    d.ui_in.value=0
    d.uio_in.value=0
    d.rst_n.value=0
    await tick(d)
    d.rst_n.value=1
    for byte, period in [(0xa6,8),(0x39,13)]:
        bits=[0]+[(byte>>i)&1 for i in range(8)]+[1]
        await load(d, [(b<<6)+period-1 for b in bits]+[192])
        for b in bits:
            for _ in range(period):
                await tick(d)
                assert int(d.uo_out.value)&3 == 2+b
        await tick(d)
        assert int(d.uo_out.value)==1
    for arrival in (1,3,None):
        await load(d,[128+5,0,192])
        for i in range(6 if arrival is None else arrival+3):
            d.uio_in.value=int(arrival is not None and i>=arrival)
            await tick(d)
        assert int(d.uo_out.value)==(5 if arrival is None else 11)
        d.ui_in.value=128
        await tick(d)
        low = int(d.uo_out.value) >> 4
        d.ui_in.value = 129
        await Timer(1, unit="ns")
        high = int(d.uo_out.value) >> 4
        assert (high << 4 | low) == (5 if arrival is None else arrival+2)
        d.ui_in.value=0
        await Timer(1,unit="ns")
        if arrival is not None:
            assert int(d.uo_out.value)==10
            await tick(d)

@cocotb.test()
async def reset_during_long_drive_and_restart(d):
    """Interrupt a 64-cycle drive, then replay the image after reset."""
    d.ena.value = 1
    d.rst_n.value = 0
    d.ui_in.value = 0
    d.uio_in.value = 0
    await tick(d)
    d.rst_n.value = 1
    await load(d, [63, 192])
    await tick(d)
    assert int(d.uo_out.value) == 2
    d.rst_n.value = 0
    await Timer(2, unit="ns")
    assert int(d.uo_out.value) == 1  # Reset asserts even with a stopped clock.
    await tick(d)
    assert int(d.uo_out.value) == 1
    assert int(d.uio_oe.value) == 0
    d.rst_n.value = 1
    d.ui_in.value = 32
    await tick(d)
    d.ui_in.value = 0
    for _ in range(64):
        await tick(d)
        assert int(d.uo_out.value) == 2
    await tick(d)
    assert int(d.uo_out.value) == 1


@cocotb.test()
async def read_timeout_while_selected(d):
    """Read both halves of 0x85 repeatedly while an active-low CS is held."""
    d.ena.value = 1
    d.ui_in.value = 0
    d.uio_in.value = 0
    d.rst_n.value = 0
    await tick(d)
    d.rst_n.value = 1
    await load(d, [63, 63, 0x85])  # 128 low clocks, then a six-sample wait
    for _ in range(134):
        await tick(d)
    for command, expected in [(0, 0x04), (0x81, 0x84), (0x80, 0x54),
                              (0x81, 0x84), (0, 0x04)]:
        d.ui_in.value = command
        await Timer(1, unit="ns")
        assert int(d.uo_out.value) == expected
        await tick(d)
        assert int(d.uo_out.value) == expected
