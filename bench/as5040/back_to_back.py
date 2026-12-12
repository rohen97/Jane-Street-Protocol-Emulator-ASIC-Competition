"""One start, no reset/reload/FIFO reads. The fourth select gets a 20 ns reply."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from run import HERE, PERIOD_NS, Program, State, compile_verilog, emulate


def pio_attempts(filename, reply_on, arrival=20):
    program = Program((HERE / filename).read_text())
    selects, releases, reports = [], [], []
    def gpio(cycle: int):
        sampled = (cycle - 2) * PERIOD_NS
        if len(selects) < reply_on:
            return 0
        start = selects[reply_on - 1]
        end = releases[reply_on - 1] if len(releases) >= reply_on else float("inf")
        return 2 * int(start + arrival <= sampled < end)

    for before, after in emulate(
        list(program.assembled), initial_state=State(pin_values=1, pin_directions=1),
        input_source=gpio, jmp_pin=1, side_set_count=1, side_set_base=0,
        wrap_target=program.pio_kwargs["wrap_target"], wrap_top=program.pio_kwargs["wrap"],
        shift_isr_right=False, auto_push=True, push_threshold=3,
        stop_when=lambda _, state: state.clock >= max(101, reply_on * 21 + 10),
    ):
        now = before.clock * PERIOD_NS
        if (before.pin_values ^ after.pin_values) & 1:
            if after.pin_values & 1:
                releases.append(now)
            else:
                if releases:
                    assert now - releases[-1] >= 500
                selects.append(now)
        if len(after.receive_fifo) > len(before.receive_fifo):
            reports.append(("match" if after.pin_values & 1 else "timeout",
                            after.receive_fifo[-1]))
    if filename == "success_only.pio":
        assert len(program.assembled) == 9
        assert selects == [840 * index for index in range(reply_on)], selects
        assert releases[:-1] == [start + 240 for start in selects[:-1]], releases
        assert releases[-1] == selects[-1] + arrival + 140, releases
    else:
        print(filename, "reply_on", reply_on, "select_ns", selects, "release_ns", releases, "reports", reports)
    return reports, len(selects)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("models", type=Path, nargs="+")
    parser.add_argument("--retry-gates", action="store_true", help="also test retry on a netlist built with the new command")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        for name, sources in [("rtl", [HERE.parents[1]/"src/project.v"]),
                              ("gates", [*args.models, args.netlist])]:
            exe = Path(directory)/name
            compile_verilog(exe, sources)
            for reply_on, expected in [(1, "OBS 1 3 120 160"), (4, "OBS 0 5 200 -1")]:
                lines = subprocess.check_output(
                    ["vvp", exe, "+REPLY_NS=20", f"+REPLY_ON={reply_on}"],
                    cwd=HERE, timeout=30, text=True).splitlines()
                assert "REQUESTS 1" in lines and expected in lines, lines
                print(name, "reply_on", reply_on, "requests=1", expected)
            if name == "rtl" or args.retry_gates:
                lines = subprocess.check_output(
                    ["vvp", exe, "+RETRY", "+REPLY_NS=20", "+REPLY_ON=4"],
                    cwd=HERE, timeout=30, text=True).splitlines()
                assert "REQUESTS 4" in lines and "OBS 1 81 2640 200" in lines, lines
                print(name, "retry: three timeouts, fourth matched", lines)
    assert pio_attempts("probe.pio", 1) == ([("match", 3)], 1)
    assert pio_attempts("probe.pio", 4) == ([("timeout", 5)], 1)
    assert pio_attempts("retry.pio", 4) == ([("timeout", 5)] * 3 + [("match", 3)], 4)
    for attempt in (1, 4, 64):
        for arrival, sample in [(20, 3), (60, 4), (100, 5)]:
            result = pio_attempts("success_only.pio", attempt, arrival)
            assert result == ([("match", sample)], attempt), result
    print("PASS 18-byte success-only PIO, attempts 1/4/64, samples 3/4/5")


if __name__ == "__main__":
    main()
