"""Scratch-only logic variants and ABC mapping. No modification to the submitted chip."""
from pathlib import Path
import csv
import hashlib
import re
import subprocess
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
LIB='https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e73adb4045731ddec21634146d536380057f6a26/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_slow_1p08V_125C.lib'
HASH='3ee222c580ba33acb2131ac2bf224ff8ee9700751835b73aaec72b670bb31d3c'
NEW='(sample & mask) == (levels & mask)'
OLD='((sample ^ levels) & mask) == 0'
TOP='tt_um_rohen_engine'

def command(work,ys):
    result=subprocess.run(['yosys','-Q','-p',ys],cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if result.returncode:
        raise RuntimeError(result.stdout[-1600:])
    return result.stdout

def explore(folder):
    folder.mkdir(exist_ok=True,parents=True)
    lib=folder/'slow.lib'
    if not lib.exists(): urllib.request.urlretrieve(LIB,lib)
    assert hashlib.sha256(lib.read_bytes()).hexdigest()==HASH
    source=(ROOT/'src/project.v').read_text()
    assert source.count(OLD)==1
    (folder/'miter.v').write_text(f'module m(input [3:0] sample,mask,levels,output same); assign same=({OLD})==({NEW}); endmodule')
    assert 'SUCCESS!' in command(folder,'read_verilog miter.v; prep -top m; sat -verify -prove same 1')
    print('PASS masked equality for every binary input')
    rows=[]
    for name,src in [('baseline',source),('premask',source.replace(OLD,NEW))]:
        (folder/'top.v').write_text(src)
        if name=='premask':
            subprocess.run([sys.executable,'-B',str(ROOT/'test/v4_protocol.py'),str(folder/'top.v')],check=True)
            subprocess.run([sys.executable,'-B',str(ROOT/'test/v2_resilience.py'),str(folder/'top.v')],check=True)
        command(folder,f'read_verilog top.v; synth -flatten -top {TOP} -noabc; dfflibmap -liberty slow.lib; write_rtlil mapped.il')
        for mhz in [50,55,60,65]:
            ps=round(1e6/mhz)
            log=command(folder,f'read_rtlil mapped.il; abc -liberty slow.lib -D {ps}; clean; stat -liberty slow.lib; ltp -noff')
            (folder/f'{name}-{mhz}.log').write_text(log)
            area=float(re.findall(r"Chip area for module .*?:\s*([.\d]+)",log)[-1])
            depth=int(re.findall(r'Longest topological path .*?length=(\d+)',log)[-1])
            rows.append([name,mhz,ps,area,depth])
            print(rows[-1],flush=True)
    with (folder/'mapping.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['logic','requested_MHz','target_ps','cell_area_um2','topological_depth'])
        w.writerows(rows)

if __name__=='__main__': explore(Path(sys.argv[1]).resolve())
