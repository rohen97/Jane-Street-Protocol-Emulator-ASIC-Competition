"""Compare OHWR latch selections with the actual V3 serial output, not pulse accuracy."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"test"))
from v2_fine import VECTORS, run
REV = "ceb0dd43509b619c706e1ed178c9e04c21bd982c"
URL = ("https://gitlab.com/api/v4/projects/ohwr%2Fproject%2Ffmc-del-1ns-2cha/"
       "repository/files/hdl%2Fffpg%2Frtl%2F")
HASHES = {
    "PulseGenerator.vhd":"fe62433ba1da2529b793b807a2885eee5059600fad1b4db9760514623898d1e8",
    "PulseGeneratorTime.vhd":"d97a2c2b3091c959808f5763b42625f45e4e0b3d542b56d3f4496af605b785a7",
    "DelayController.vhd":"00b96f01e4ba6a6ec88f9cb59c124105eafb10e6715783e1db5d303c0eb0fb9e",
}


def compare():
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for file, digest in HASHES.items():
            if len(sys.argv)>1:
                raw = (Path(sys.argv[1])/file).read_bytes()
            else:
                with urllib.request.urlopen(URL+file+"/raw?ref="+REV,timeout=45) as stream:
                    raw = stream.read()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("source mismatch: "+file)
            (work/file).write_bytes(raw)
        with (work/"vectors.txt").open("w") as stream:
            for codes in VECTORS:
                print(*codes,file=stream)
        subprocess.run(["ghdl","-a","--std=08",*HASHES,HERE/"reference.vhd"],cwd=work,check=True)
        result = subprocess.check_output(["ghdl","--elab-run","--std=08","reference"],
                                         cwd=work,stderr=subprocess.STDOUT,text=True)
        expected = list(map(int,re.findall(r"BUS (\d+)", result)))
    measured = run([])
    assert len(expected) == 64 and measured == expected
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open("w",encoding="ascii",newline="") as stream:
            print("vector,path,cern_word_hex,v3_word_hex",file=stream)
            for i,(a,b) in enumerate(zip(expected,measured)):
                print(f"{i//4},{i%4},{a:04x},{b:04x}",file=stream)
    print("PASS 64 shared data and latch words against CERN DelayController",REV)


if __name__ == "__main__":
    compare()
