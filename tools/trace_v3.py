"""Read C5 C7 then C0..C4 per physical index, in hex. Only for the V3 scenario."""
from argparse import ArgumentParser
from assemble_v2 import Record
from resilience import chronological, describe


def decode(raw):
    if len(raw)<2 or len(raw)!=2+5*(raw[0] & 31):
        raise ValueError("expected C5 C7 and one five-byte group for every slot")
    flags,cursor = raw[:2]
    slots = [Record.read(raw[i:i+5]) for i in range(2,len(raw),5)]
    return chronological(slots,flags,cursor)


def intervals(entries):
    # Offsets derived from WAIT, MARK and the two input registers.
    # Only use for adjacent events in the supplied V3 programs within one wrap.
    for left,right in zip(entries,entries[1:]):
        pair = (left.tag,right.tag)
        delta = (right.tick-left.tick) & 65535
        if pair==(0xfd,0x10):
            yield "cut to reselect", delta-1
        if pair==(0xb1,0xb2):
            yield "trigger to next select", delta-4
        if pair==(0xb2,0xb3):
            yield "next select width", delta


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("hex",nargs="+")
    args = parser.parse_args()
    data = bytes.fromhex(" ".join(args.hex))
    records = decode(data)
    for tick,tag,payload in ((x.tick,x.tag,x.payload) for x in records):
        print(tick, describe(tag,payload))
    if data[0]&128:
        print("History incomplete: overwritten or suppressed events")
    if data[0]&64:
        print("Lane stopped on timeout")
    for label,ticks in intervals(records):
        print(label,ticks,"ticks assuming no full wrap between adjacent markers")
