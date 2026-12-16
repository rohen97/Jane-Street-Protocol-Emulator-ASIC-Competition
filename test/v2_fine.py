"""Use a real lane program to load the four external paths, including a one-code sweep."""
from pathlib import Path
import sys
import tempfile

from pin_sim import simulate
from fine_delay import streams

VECTORS = [(0, 0, 1, 0), (1, 0, 0, 1), (1023, 0, 0, 1023),
           (511, 512, 512, 511), (257, 17, 53, 470), (0, 1023, 1023, 0)]
VECTORS += [tuple(1 << ((i+j)%10) for j in range(4)) for i in range(10)]


def run(sources):
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        with (work/"fine.txt").open("w") as out:
            for index, codes in enumerate(VECTORS):
                print(index,file=out)
                for image in streams(codes):
                    print(len(image),image.hex(" "),file=out)
        log = simulate("v2_fine",work,list(map(Path,sources)))
    blocks = log.split("CASE ")[1:]
    assert len(blocks)==len(VECTORS)
    for index, block in enumerate(blocks):
        start, edge = {}, {}
        for line in block.splitlines():
            if line.startswith("IN "):
                path, code, t = map(int,line.split()[1:])
                assert path not in start and code == VECTORS[index][path]
                start[path] = t
            if line.startswith("EDGE "):
                path, t = map(int,line.split()[1:])
                assert path not in edge
                edge[path] = t
        assert start[0]==start[2] and start[1]==start[3]==start[0]+80000
        for path,code in enumerate(VECTORS[index]):
            assert edge[path]-start[path] == 2200+10*code
        print("PASS codes",*VECTORS[index],"ideal relative starts and widths (ps)",
              edge[2]-edge[0],edge[1]-edge[0],edge[3]-edge[2])

    words = [int(line.split()[1]) for line in log.splitlines() if line.startswith("BUS ")]
    assert len(words)==4*len(VECTORS)
    return words


if __name__ == "__main__":
    run(sys.argv[1:])
