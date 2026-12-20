"""Reproduce the paired controller traces, report raw outcomes and conditional tails."""
import csv
import math
import sys
from pathlib import Path
from collections import deque
from statistics import mean

from adafruit_pioasm import Program
from pioemu import State, emulate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"test"))
from v2_resilience import run


def quiet_command(case, oe):
    """Include the boundary before selection and both halves of every command bit."""
    start = case.selects[1]
    t = 1
    for levels, duration in case.runs:
        if t >= start and not levels & 16:
            assert t > start and t <= len(oe)
            return not any(oe[start-1:t])
        t += duration
    raise ValueError("missing end of second command")


def observe(case, recovery):
    if recovery:
        program = Program((HERE/"poll.pio").read_text())
        fifo = [int(f"{0x5565:016b}"[::-1], 2)]*2
    else:
        # Align timing injection with tick 8 of the V3 data path. The PIO
        # implementation takes five ticks without this deliberate delay.
        skew = case.config.skew
        program = Program((HERE/"delay.pio").read_text().replace("SKEW",str(2+skew)))
        fifo = [1, (0x5565 << 16) | 1]
    assert len(program.assembled) <= 32
    pins = bytearray([1])
    for value, length in case.runs:
        pins.extend([value & 7]*length)

    def gpio(clock: int):
        return pins[clock-2] if clock >= 2 else 1

    oe = bytearray()
    data = bytearray()
    for before, after in emulate(
        list(program.assembled), initial_state=State(transmit_fifo=deque(fifo)), input_source=gpio,
        set_base=3, set_count=1 if recovery else 2, out_base=3, out_count=1,
        jmp_pin=0, shift_osr_right=recovery, wrap_target=program.pio_kwargs["wrap_target"],
        wrap_top=program.pio_kwargs["wrap"], stop_when=lambda _, s: s.clock >= len(pins),
    ):
        count = after.clock - before.clock
        oe.extend([after.pin_directions & 8]*count)
        data.extend([after.pin_directions & after.pin_values & 24]*count)
    assert len(oe) >= len(pins)
    # A released line never counts as a valid zero.
    readings = [int(bool(data[t-1] & 8)) if oe[t-1] else -1 for t in case.samples]
    assert readings[:-16] == case.expected[:-16], (case.name, readings)
    if not recovery:
        assert [i for i,v in enumerate(data) if v & 16] == list(range(case.pulse,case.pulse+4))
    last = case.releases[0]
    assert oe[last-1]
    return (readings[-16:] == case.expected[-16:],
            quiet_command(case, oe) if recovery else True,
            next((i for i in range(case.gap) if not oe[last+i]), None),
            len(program.assembled))


def percentile(values, p):
    return sorted(values)[math.ceil(len(values)*p/100)-1] if values else ""


def observations(results):
    for case, result in results:
        if case.idle or case.name.startswith("wrap"):
            continue
        a,b,bits,pulses = result
        recovery = case.cut >= 0
        matched, quiet, release, words = observe(case, recovery)
        if not recovery:
            assert matched
        # First completed good frame after CS interruption or late sample.
        # In the skew sweep the follow-up is scheduled regardless of parity.
        if recovery:
            origin = a[1][0]-2
            assert origin == case.releases[0]
            group, control = "cut_gap", case.gap
            rejected = ""
        else:
            origin = bits[31][0]
            group, control = "added_ticks", case.config.skew
            rejected = sum(bit for _,bit in bits[16:32]) % 2
        # Pin checks already enforce a quiet command and zero-edge release.
        v3_good = [value for _,value in bits[-16:]] == case.expected[-16:]
        delta = bits[-1][0]-origin
        yield [case.name, group, control, case.gap, case.cut, case.pulse or "",
               rejected, int(v3_good), int(matched), int(quiet), 0, release if release is not None else "",
               delta, delta if matched and quiet else "", sum(map(len,case.config.images())),words]


def summarize(rows):
    for group,control in sorted({(r[1],r[2]) for r in rows}):
        part = [r for r in rows if (r[1],r[2]) == (group,control)]
        for target,index in [("V3",12),("PIO",13)]:
            values = [r[index] for r in part if r[index] != ""]
            faults = sum(r[6] for r in part) if group == "added_ticks" else ""
            yield [group,control,target,len(part),faults,len(values),
                   round(mean(values),2) if values else "",percentile(values,95),percentile(values,99)]


if __name__ == "__main__":
    destination = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    rows = list(observations(run()))
    assert len(rows) == 300
    for file,header,items in [
        ("trials.csv","case,group,setting,gap,cut_bit,trigger_tick,parity_rejected_both,v3_good,pio_word_ok,pio_command_quiet,v3_release_edges,pio_release_before_select_tick,v3_next_valid_ticks,pio_next_valid_ticks,v3_total_words,pio_responder_words",rows),
        ("summary.csv","group,setting,target,trials,parity_rejections,valid_followups,mean_ticks,p95_ticks,p99_ticks",summarize(rows)),
    ]:
        with (destination/file).open("w",newline="") as out:
            print(header,file=out)
            csv.writer(out,lineterminator="\n").writerows(items)
