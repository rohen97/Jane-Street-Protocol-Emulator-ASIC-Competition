"""Differential test at the state-machine input, after synchronisation."""
import subprocess, tempfile, os, shlex
from collections import deque
from pathlib import Path
from adafruit_pioasm import Program
from pioemu.emulation import emulate
from pioemu.state import State

here=Path(__file__).resolve().parent

def compare(exe, program, pins):
    words=list(Program(program.read_text()).assembled)
    data=' '.join(map(str,[len(words),*words,*pins]))
    lines=subprocess.check_output([exe],input=data,text=True).splitlines()
    def source(clock: int):
        return pins[clock]
    steps=emulate(words,stop_when=lambda op,s:s.clock>=len(pins),
                  initial_state=State(transmit_fifo=deque([0x06aa]*2)),
                  input_source=source,out_base=3,out_count=1,set_base=3,set_count=1,
                  wrap_top=len(words)-1)
    latch=0
    mismatches=0
    for i,((prev,s),line) in enumerate(zip(steps,lines,strict=True)):
        pc,d,v=map(int,line.split())
        assert (s.program_counter,(s.pin_directions>>3)&1)==(pc,d),(i,s,line)
        # The library shares a single pin value with the input source.
        # Keep the last explicit OUT separately when pins become inputs.
        if words[prev.program_counter]==0x6001:
            latch=(s.pin_values>>3)&1
        if d:
            assert latch==v,(i,s,line)
            if ((s.pin_values>>3)&1)!=v:
                assert pc in (8,9),(i,s,line)
                mismatches+=1
    assert i+1==len(pins)
    return mismatches

with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/('trace.exe' if os.name=='nt' else 'trace')
    subprocess.run([*shlex.split(os.getenv('CXX','g++')),'-std=c++17',here/'trace.cpp','-o',exe],check=True)
    total=0
    differences=0
    for half in (10,25,50):
        for cut in (1,8,15,16):
            for gap in (1,2,8,50):
                frame=[0]*half+[2]*half
                pins=[1]*10+frame*(8+cut)+[1]*gap+frame*24+[1]*20
                for path in ('v3/poll.pio','v4/helper.pio'):
                    differences+=compare(exe,here.parent/path,pins)
                    total+=len(pins)
    print('Raw differences before OUT',differences)
    print('PASS 48 paired schedules,',total,'machine cycles')
