"""Replay identical mode-0 interruptions on both RTL revisions and polling PIO."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import observe
from v2_resilience import campaign, Trial
from pin_sim import simulate
from resilience import Scenario, host_bytes
from recovery import programs

FROZEN = "39bdc825d8bec9927d6c1c0b5914cf6961c423fc"


def replay(work, cases, old):
    sources = []
    if old:
        path = work/"baseline.v"
        path.write_bytes(subprocess.check_output(["git","show",FROZEN+":src/project.v"]))
        sources.append(path)
        a,b = programs(255,guarded=True)
        # Same reply as V3 and PIO, including the final bit.
        assert (a[7],a[19]) == (0x405560,0x180000)
        a[7],a[19] = 0x405565,0x188000
        image = host_bytes(a,b)
    else:
        image = host_bytes(*cases[0].config.images())
    with (work/"scenarios.txt").open("w") as out:
        for c in cases:
            print(len(image),image.hex(" "),len(c.runs),file=out)
            for segment in c.runs:
                print(*segment,file=out)
    blocks = simulate("three_way",work,sources).split("RUN ")[1:]
    assert len(blocks)==len(cases)
    for c,block in zip(cases,blocks):
        values = [int(s.split()[1]) for s in block.splitlines() if s.startswith("BIT ")]
        assert len(values)==len(c.expected) and values[:-16]==c.expected[:-16]
        yield int(values[-16:]==c.expected[-16:]),int("QUIET 1" in block),int("FAULT 1" in block)


cases = [c for c in campaign() if c.cut>=0]
assert len(cases)==180
control = Trial("control",Scenario(every=255,post=2))
control.hold(1,8)
control.frame(half=16)
control.frame(half=16)
cases.append(control)
with tempfile.TemporaryDirectory() as folder:
    old,new = [list(replay(Path(folder),cases,flag)) for flag in (True,False)]
assert old.pop()==new.pop()==(1,1,0)
cases.pop()
writer = csv.writer(sys.stdout,lineterminator="\n")
writer.writerow("case,gap_ticks,v2_word,v2_quiet,v2_timeout,v3_word,v3_quiet,v3_timeout,pio_word,pio_quiet".split(","))
for c,left,right in zip(cases,old,new):
    matched,quiet,*_ = observe(c,True)
    writer.writerow([c.name,c.gap,*left,*right,int(matched),int(quiet)])
