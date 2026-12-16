"""Compare independent program construction paths and reject malformed images."""
from pin_sim import ROOT
from assemble_v2 import Record, assemble, host_bytes
from v2_reactive import responder, trigger


def read(name):
    return assemble((ROOT / "examples/v2" / (name + ".asm")).read_text(encoding="utf-8"))


def check():
    a, b = read("responder"), read("trigger")
    assert assemble("AUTO selected\nselected: WINDOW 15\nTRIP 0xa1") == [0xe60001,0xe2000f,0x9001a1]
    assert assemble("GUARD\nFRAMES 100\nADVANCE 1") == [0xe40000, 0x700164, 0x800101]
    assert a == responder() and b == trigger()
    assert read("probe") == [0xe80003, 0x13301d, 0x132000, 0x388007, 0x900001, 0x13301d, 0]
    assert assemble("""
        DRAIN 3
        COUNT 255
again:  IN 3 2 3 1024
        UPDATE 2 0 1 256
        BNE address 0xa4 again
        BEQ bit0 0 2
        BNE bit7 128 1
        BEQ bits01 2 0
        AWAIT 1048576
        LIMIT 64
        WAIT 15 0 4096
        MARK 0
    """) == [0xe00003, 0x7000ff, 0x632fff, 0xf201ff, 0xba1482, 0xb10002,
             0xbb1001, 0xb50040, 0xdfffff, 0xe8003f, 0x2f0fff, 0x900000]
    assert host_bytes([0x123abc], []) == bytes.fromhex("4e 40 51 52 53 5a 5b 5c 41 4a 00")
    assert len(host_bytes(a, b)) == 191
    assert len(assemble("STOP\n" * 32)) == 32
    assert Record.read(bytes.fromhex("60 55 02 12 34")) == Record(0x5560, 2, 0x3412)
    for source in ["STOP\n" * 33, "JUMP missing", "NEXT 1", "BEQ bits 1 0",
                   "NEXT end\nend:", "x: STOP\nx: STOP", "CAPTURE 4", "COUNT 0", "WINDOW 16", "AUTO 1", "TRIP 256", "FRAMES 0", "ADVANCE 1",
                   "MARK -1", "LIMIT 65", "WAIT 0 0 0", "UPDATE 1 0 0 257",
                   "AWAIT 1048577", "LOAD 65536", "DRIVE 16 0 2", "STOP 0", "HALT"]:
        try:
            assemble(source)
        except ValueError:
            continue
        raise AssertionError(f"accepted {source!r}")
    print("PASS V2 labels, instruction fields, host bytes, event decoding and error cases")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    check()
