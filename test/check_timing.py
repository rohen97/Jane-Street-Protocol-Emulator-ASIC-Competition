"""Require clean fanout, slew, capacitance and timing at each CMOS5L corner."""
import csv
import math
import sys


with open(sys.argv[1], encoding="utf-8", newline="") as source:
    metrics = dict(csv.reader(source))

checks = {
    "fanout": "design__max_fanout_violation__count",
    "slew": "design__max_slew_violation__count",
    "capacitance": "design__max_cap_violation__count",
    "setup violations": "timing__setup_vio__count",
    "hold violations": "timing__hold_vio__count",
    "setup slack": "timing__setup__ws",
    "hold slack": "timing__hold__ws",
}
corners = {"nom_fast_1p32V_m40C", "nom_typ_1p20V_25C", "nom_slow_1p08V_125C"}
corners.update(key.split("__corner:")[1] for key in metrics
               if key.startswith("timing__setup__ws__corner:"))
failures = []
for corner in sorted(corners):
    for label, metric in checks.items():
        value = float(metrics.get(f"{metric}__corner:{corner}", "nan"))
        print(f"{corner} {label}: {value:.6g}")
        valid = value >= 0 if label.endswith("slack") else value == 0
        if not math.isfinite(value) or not valid:
            failures.append(f"{corner} {label} = {value}")
if failures:
    sys.exit("\n".join(failures))
