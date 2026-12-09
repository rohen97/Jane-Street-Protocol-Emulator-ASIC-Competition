"""Compare two recorded RTL revisions with Yosys and a one-step induction proof."""
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REVISIONS = {
    "original": "dd60524d2e380f7bae993b75f67aff8a012fca05",
    "revised": "4d55f9b8f8e23f3a8d5fab54d71fc72c3e6b3223",
}


def instrument(name, revision):
    rtl = subprocess.check_output(
        ["git", "show", f"{revision}:src/project.v"], cwd=ROOT, text=True
    )
    header, body = rtl.split(");", 1)
    header = header.replace("tt_um_rohen_engine", name)
    words = ", ".join(f"program_ram[{addr}]" for addr in range(16))
    # An idle duration count is private and is cleared at program start.
    probes = """
assign state_o = {pc, (running ? elapsed : 6'd0), ticks, stamp,
                  running, tx, timeout_flag, matched, meta, sample};
"""
    probes += "assign mem_o = {" + words + "};\n"
    return (header + ", output [31:0] state_o, output [127:0] mem_o);"
            + body.replace("endmodule", probes + "endmodule"))


def comparison_top():
    top = ["module comparison(input clk, ena, rst_n, input [7:0] ui_in, uio_in,",
           "                  output equal, ram_equal);"]
    for name in REVISIONS:
        top.extend([
            f"wire [31:0] state_{name}; wire [127:0] mem_{name};",
            f"wire [7:0] out_{name}, io_{name}, oe_{name};",
            f"{name} dut_{name}(.clk(clk), .ena(ena), .rst_n(rst_n),",
            "    .ui_in(ui_in), .uio_in(uio_in),",
            f"    .uo_out(out_{name}), .uio_out(io_{name}), .uio_oe(oe_{name}),",
            f"    .state_o(state_{name}), .mem_o(mem_{name}));",
        ])
    top.extend(["assign ram_equal = mem_original == mem_revised;",
                "assign equal = ram_equal && state_original == state_revised",
                "    && out_original == out_revised && io_original == io_revised",
                "    && oe_original == oe_revised;", "endmodule"])
    return "\n".join(top)


def main():
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for name, revision in REVISIONS.items():
            (work / f"{name}.v").write_text(instrument(name, revision))
        (work / "comparison.v").write_text(comparison_top())
        (work / "proof.ys").write_text("""
read_verilog original.v revised.v comparison.v
prep -top comparison -flatten
memory_map
opt
# Reset establishes equivalence given identical, arbitrary initial program RAM.
sat -seq 2 -set-at 1 rst_n 0 -set-at 1 ram_equal 1 -prove equal 1 -prove-skip 1 -verify
# Every common next input preserves equivalence from related states.
sat -seq 2 -set-at 1 equal 1 -prove equal 1 -prove-skip 1 -verify
""")
        subprocess.run(["yosys", "-Q", "-s", "proof.ys"], cwd=work, check=True)


if __name__ == "__main__":
    main()
