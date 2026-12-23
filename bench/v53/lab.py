"""Run real firmware via the public host pins, using 20 ns ticks."""
import subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from assemble_v2 import assemble, host_bytes

class Lab:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.bin = Path(self.temp.name)/'chip'
        subprocess.run(['iverilog','-g2012','-s','bench','-o',self.bin,
                        ROOT/'src/project.v', HERE/'bench.v'], check=True)

    def run(self, source, events, spi=False):
        b = assemble((ROOT/'examples/v2/trigger.asm').read_text()) if spi else []
        image = host_bytes(assemble(source), b)
        rows = [f"20 {33 if spi else 0} {u}" for u in image]
        rows.extend(f"{n} {p} 0" for n,p in events)
        proc = subprocess.run(['vvp',self.bin],input='\n'.join(rows)+'\n',
                              capture_output=True,text=True,check=True,timeout=30)
        return [tuple(map(int,row.split())) for row in proc.stdout.splitlines()
                if row and row[0].isdigit()]

    def pair(self, half, gap, cut, word=0x5560, phase=1):
        source = (HERE.parent/'v52/sensor.asm').read_text()
        source = source.replace('0x5560',hex(word)).replace('0x5561',hex(word^1))
        events = [(200+phase,33)]
        want = []
        for cmd,size,value in [(37,cut,word),(165,16,word^1),(37,16,word)]:
            for i in range(8+size):
                pin = 4*((cmd>>(7-i))&1) if i<8 else 0
                events.extend([(half,pin),(0,0),(half,pin+2)])
                want.append('-' if i<8 else str((value>>(23-i))&1))
            if size<16:
                events.append((140,0))
            events.extend([(gap,33),(0,0)])
            want.append('-')
        samples=self.run(source,events,True)
        got=['-' if not oe&8 else str((out>>3)&1) for oe,out,_ in samples]
        assert len(want)==len(got)
        return dict(expected=''.join(want),observed=''.join(got),ok=got==want,
                    program=source,load=host_bytes(assemble(source),assemble(
                    (ROOT/'examples/v2/trigger.asm').read_text())).hex())

def challenge(lab):
    source=(HERE/'xor.asm').read_text()
    events=[(200,0)]
    expected=[]
    cases=['101','101','100']+[format(i,'0%db'%n) for n in range(1,9) for i in range(2**n)]
    for j,msg in enumerate(cases):
        events.append((20*(1+j%999),0))
        for i,bit in enumerate(msg):
            last=i==len(msg)-1
            pin=2*int(bit)+4*last
            events.extend([(300,pin+1),(0,0),(100,pin+1),(300,pin),(0,0),(100,pin)])
            expected.extend([(8,8*(msg.count('1')%2)) if last else (0,0),(0,0)])
    events.extend([(100000,0),(0,0)])
    samples=lab.run(source,events)
    assert len(samples)==len(expected)+1
    for i,((oe,out,status),ref) in enumerate(zip(samples,expected)):
        assert (oe&15,out&oe&15)==ref and status&1,(i,oe,out,status,ref)
    assert samples[-1][0]==0 and not samples[-1][2]&1
    print('PASS XOR',len(assemble(source)),'slots',len(cases),'messages',len(expected),'samples and idle halt')

if __name__=='__main__':
    lab=Lab()
    challenge(lab)
    for half in (100,200,500):
        print(half, lab.pair(half,40,8)['ok'])
