"""Generate a replayable sequence of independently rearmed encoder probes."""
import argparse
import json
import random
from pathlib import Path


def generate(seed, count):
    rng = random.Random(seed)
    arrivals = []
    phases = [ns for ns in range(1, 161) if ns % 40]
    while len(arrivals) < count:
        draw = rng.random()
        if draw < 0.12:
            arrivals.extend([None] * rng.randint(2, 6))
        elif draw < 0.55:
            arrivals.append(120 + rng.choice([-3, -2, -1, 1, 2, 3]))
        else:
            arrivals.append(rng.choice(phases))
    return {"seed": seed, "reply_ns": arrivals[:count]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--count", type=int, default=128)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    args.output.write_text(json.dumps(generate(args.seed, args.count), indent=2) + "\n")
