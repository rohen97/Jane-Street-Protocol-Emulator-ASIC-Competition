"""Emit a bit-parallel evaluator of the flattened, zero-delay IHP circuit.
Reject any unsupported cell, clock or clear. No RTL is used to derive equations.
"""

import sys, json
from pathlib import Path
from graphlib import TopologicalSorter


def generate(path):
    top = json.loads(Path(path).read_text())["modules"]["tt_um_rohen_engine"]
    ports = {k: v["bits"] for k, v in top["ports"].items()}
    (clk,) = ports["clk"]
    (rst,) = ports["rst_n"]
    state = {}
    logic = {}
    for c in top["cells"].values():
        op = c["type"]
        if op == "$scopeinfo":
            continue
        pins = {k: single(v) for k, v in c["connections"].items()}
        if op == "$adff":
            p = c["parameters"]
            assert pins["CLK"] == clk and int(p["CLK_POLARITY"], 2) == 1
            assert int(p["ARST_POLARITY"], 2) == int(p["ARST_VALUE"], 2) == 0
            state[pins["Q"]] = pins["D"], pins["ARST"]
        else:
            assert op in ("$and", "$or", "$xor", "$not")
            logic[pins["Y"]] = (op, [pins[k] for k in ("A", "B") if k in pins])
    assert len(state) == 3317
    expr = {"0": "0ULL", "1": "~0ULL", ports["ena"][0]: "in.ena" if "--vpi" in sys.argv else "~0ULL", rst: "in.reset_n"}
    for group, name in [("ui_in", "ui"), ("uio_in", "pad")]:
        for bit, k in enumerate(ports[group]):
            expr[k] = f"in.{name}[{bit}]"
    for i, q in enumerate(state):
        expr[q] = f"q[{i}]"
    order = list(
        TopologicalSorter({y: args for y, (_, args) in logic.items()}).static_order()
    )
    # Combinational logic uses no clock signal. Asynchronous clears depend
    # only on reset and the two chip-select inputs in this specific netlist.
    clear = {}
    for q, (_, r) in state.items():
        if r in (rst, "1"):
            clear[q] = expr[r]
        else:
            op, args = logic[r]
            assert op == "$not" and args[0] in ports["uio_in"][::4]
            clear[q] = "~" + expr[args[0]]
    assert sum(r != "1" for _, r in state.values()) == 369

    def cone(targets):
        needed = set(targets)
        for y in reversed(order):
            if y in needed and y in logic:
                needed.update(logic[y][1])
        for y in order:
            if y not in needed or y not in logic:
                continue
            op, inputs = logic[y]
            args = [expr[x] for x in inputs]
            value = (
                "~" + args[0]
                if op == "$not"
                else {"$and": " & ", "$or": " | ", "$xor": " ^ "}[op].join(args)
            )
            expr[y] = f"w{y}"
            print(f"const U w{y} = {value};")

    print("static U q[3317];")
    print("void step(const Row& in) {")
    for q, c in clear.items():
        if c != "~0ULL":
            print(f"{expr[q]} &= {c};")
    print("if (!in.edge) return;")
    cone(d for d, r in state.values())
    # All D inputs must be sampled before any Q output changes.
    for i, (q, (d, _)) in enumerate(state.items()):
        print(f"const U n{i} = {expr[d]} & {clear[q]};")
    for i, q in enumerate(state):
        print(f"{expr[q]} ^= ({expr[q]} ^ n{i}) & in.edge;")
    print("}")
    print("void outputs(const Row& in, U* result) {")
    out = ports["uio_oe"] + ports["uio_out"] + ports["uo_out"]
    cone(out)
    for i, w in enumerate(out):
        print(f"result[{i}] = {expr[w]};")
    print("}")


def single(seq):
    (x,) = seq
    return x


if __name__ == "__main__":
    generate(sys.argv[1])
