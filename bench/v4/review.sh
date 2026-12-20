#!/bin/sh
# Run from a full clone on Linux with the dependencies in README.md.
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"
out=${1:-$(mktemp -d)}
mkdir -p "$out"
out=$(cd "$out" && pwd)
echo "Saving the regenerated evidence in $out"
python3 -B test/prove_v2.py
sh bench/v4/run.sh "$out"
python3 -B bench/v4/verify.py "$out"
python3 -B bench/v4/variants.py "$out"
python3 -B bench/v4/build.py "$out" "$out/site"
python3 -B bench/v4/silicon.py bench/v4/layout "$out/site"
echo "Open $out/site/viewer.html"
