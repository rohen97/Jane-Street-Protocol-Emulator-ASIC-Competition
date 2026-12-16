"""Select delay codes from measured data. --demo uses only synthetic observations."""
from argparse import ArgumentParser
import csv
from math import sin
from random import Random
from statistics import median


def table(rows):
    paths = [[[] for _ in range(1024)] for _ in range(4)]
    for path, code, delay in rows:
        if not (0 <= path < 4 and 0 <= code < 1024 and 0 < delay < float("inf")):
            raise ValueError("invalid path, code or delay")
        paths[path][code].append(delay)
    if any(len(samples)<3 for line in paths for samples in line):
        raise ValueError("capture all 1024 codes for all four paths at least three times")
    return [[median(samples) for samples in line] for line in paths]


def nearest(line, target):
    if not min(line)<=target<=max(line):
        raise ValueError("requested delay outside calibrated range")
    # Do not assume monotonic code transitions.
    return min(range(len(line)),key=lambda code:abs(line[code]-target))


def demo():
    # Intentionally imperfect example with per-path offsets, slope error,
    # ripple and independent random read noise. No physical measurements.
    rng = Random(404)
    def source(path,code):
        return (2200 + (path-1)*50 + (10+0.07*(path-2))*code +
                19*sin(code/14) + 9*(code%2) + rng.gauss(0,5))
    paths = table((p,c,source(p,c)) for p in range(4) for c in range(1024) for _ in range(5))
    raw, adjusted = [], []
    for p in range(4):
        for target in range(3000,12001,50):
            nominal = (target-2200)//10
            calibrated = nearest(paths[p], target)
            raw.append(abs(source(p,nominal)-target))
            adjusted.append(abs(source(p,calibrated)-target))
    print("SYNTHETIC ONLY: held-out observations",len(raw))
    for label, values in (("nominal", raw),("calibrated", adjusted)):
        print(label, "median absolute error %.2f ps, max %.2f ps" % (median(values),max(values)))
    assert median(adjusted)<median(raw)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--csv",help="capture with columns path,code,delay_ps")
    parser.add_argument("--target",nargs=4,type=float)
    args = parser.parse_args()
    if args.demo:
        demo()
    elif args.csv and args.target:
        with open(args.csv,newline="") as stream:
            paths = table((int(row["path"]),int(row["code"]),float(row["delay_ps"]))
                          for row in csv.DictReader(stream))
        print(*[nearest(line,t) for line,t in zip(paths,args.target)])
    else:
        parser.error("supply --demo or --csv and four target delays")
