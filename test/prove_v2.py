"""Prove V2 lane invariants and check a deliberate deadline regression with Yosys."""
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]

# The monitors only observe the lane. The real instruction fetch, sample
# synchronizer, register file and event RAM are part of each SAT problem.
PORTS = """
    , input [3:0] allowed
    , output safe, transition_ok, legal, confined, stable
"""

MONITORS = """
    // State invariants. Count bounds also make the truncated RAM addresses safe.
    assign safe = (used == 16 || tail == used[3:0]) && (!fired || rolling) &&
                  (!recover || guarded) && (!guarded || (!oe[0] && (!pads[0] || !oe[3]))) && length <= 32 && used <= 16 && !(busy && fault) &&
                  ((active && busy) || oe == 0) &&
                  !(|(open_drain & enables & drive)) &&
                  !(|(open_drain & oe & drive));

    // Direction is a separate, conditional theorem. Each lane may use an
    // arbitrary fixed subset of its pins, including the empty and full masks.
    wire executing = active && busy && !abort_run && !start;
    wire final_release = op == WAIT_STOP && ins[19:16] == 1 && ins[12];
    wire interrupted = recover && (
        (in_frame && !final_release && (sample[0] || release_pipe[1])) ||
        (guarded && op == WAIT_STOP && ins[19:16] == 3 && !ins[12] && sample[0]));
    wire changes_pins = executing && !interrupted &&
        (op == DRIVE || op == UPDATE || op == IN_BIT || op == OUT_BIT);
    reg [3:0] old_allowed;
    assign stable = allowed == old_allowed;
    assign legal = !changes_pins || (ins[19:16] & ~allowed) == 0;
    assign confined = ((enables | oe) & ~allowed) == 0;

    // Independent specification of the next clock, including the final sample.
    wire watching = executing && !interrupted &&
        (op == WAIT_STOP || op == WAIT_RETRY || op == WAIT_EVENT);
    wire matches_now = op == WAIT_EVENT ? pending :
        (sample & ins[19:16]) == (ins[15:12] & ins[19:16]) ||
        (recover && in_frame && final_release && release_pipe[1]);
    wire at_limit = op == WAIT_EVENT ? {event_hi, elapsed} == ins[19:0] :
        elapsed == ins[11:0] || (guarded && op == WAIT_STOP &&
        ins[19:16] == 3 && !ins[12] && sample[0]);
    wire expired = watching && at_limit && !matches_now;
    wire again = expired && op == WAIT_RETRY && misses < retry_limit;
    wire logging = expired || (executing && (op == MARK || interrupted));
    wire writing = logging && !(fired && remaining == 0) && (used < 16 || rolling);
    wire new_run = active && !abort_run && start;
    wire [7:0] log_tag = interrupted ? 8'hfd : expired ? (again ? 8'hff : 8'hfe) : ins[7:0];

    // Check both electrical actions on a changed open-drain pin. An OUT_BIT
    // instruction takes one bit from TX in place of its literal level.
    wire [3:0] serial = 4'b1 << ins[11:10];
    wire [3:0] level = op == OUT_BIT ?
        ((ins[15:12] & ~serial) | ({4{tx[15]}} & serial)) : ins[15:12];
    wire [3:0] od_pins = changes_pins ?
        (open_drain & (op == UPDATE ? ~ins[11:8] : 4'hf)) : 4'h0;

    reg [3:0] must_release, must_pull;
    reg [5:0] expected_length, expected_misses, expected_limit, old_pc;
    reg [19:0] old_timer;
    reg [3:0] old_tail, next_tail;
    reg [4:0] recovery_pc;
    reg auto_cut, was_frozen, was_abort;
    reg [7:0] prior_frames;
    reg [3:0] prior_remaining;
    reg prior_rolling;
    reg [3:0] prior_grant;
    reg [1:0] expected_release;
    reg completed;
    reg prior_select;
    always @(posedge clk) begin
        was_frozen <= active && !start && fired && remaining == 0;
        was_abort <= !active || abort_run;
        prior_frames <= frames;
        prior_remaining <= remaining;
        prior_rolling <= rolling;
        prior_grant <= grant;
        expected_release <= {release_pipe[0],!grant[0]};
        completed <= executing && recover && final_release && matches_now;
        prior_select <= pads[0];
    end
    reg [4:0] expected_used, old_used, old_index;
    reg expected_overflow, expected_pending, accepted, hold_wait, retry, stop_wait, append;
    reg [39:0] expected_record, old_entry;
    always @(posedge clk) begin
        old_allowed <= allowed;
        must_release <= od_pins & level;
        must_pull <= od_pins & ins[19:16] & ~level;
        old_pc <= pc;
        old_tail <= tail;
        next_tail <= !active || new_run ? 0 : tail + {3'b0,writing};
        auto_cut <= executing && interrupted;
        recovery_pc <= resume_pc;
        old_timer <= {event_hi, elapsed};
        accepted <= watching && matches_now;
        hold_wait <= watching && !matches_now && !at_limit;
        retry <= again;
        stop_wait <= expired && !again;
        expected_misses <= new_run ? 0 : (again ? misses + 1 : misses);
        expected_limit <= new_run ? 63 :
            (executing && !interrupted && op == CONFIGURE && ins[19] ? ins[5:0] : retry_limit);
        expected_length <= !active || load_reset ? 0 :
                           (write && length < 32 ? length + 1 : length);
        expected_pending <= !active || abort_run || start ? 0 :
            (busy ? (from_peer || (pending && op != WAIT_EVENT)) : pending);

        old_entry <= entry;
        old_used <= used;
        old_index <= index;
        expected_used <= !active || new_run ? 0 :
                         (writing && used < 16 ? used + 1 : used);
        expected_overflow <= !active || new_run ? 0 :
                             (overflow || (logging && (used == 16 || !writing)));
        append <= writing;
        expected_record <= {ticks, log_tag, interrupted ? {2'b0,pc,repeats} : rx};
    end

    // The read address is free. Compare a newly appended entry at its
    // address and preserve every previously valid entry read at the same index.
    wire entry_ok = index >= used ? entry == 0 :
        (append && index == {1'b0,old_tail} ? entry == expected_record :
         (index != old_index || entry == old_entry));
    // AUTO cancels a partial word. In a sampled model the grant shifts
    // in one bit per selected clock. Raw select can clear it earlier.
    assign transition_ok = tail == next_tail &&
        (!auto_cut || (rx == 0 && tx == 0 && repeats == 0 && frames == prior_frames &&
                       elapsed == 0 && event_hi == 0)) &&
        (!was_abort || (!busy && enables == 0 && oe == 0)) &&
        (!was_frozen || (tail == old_tail && used == old_used && remaining == prior_remaining &&
                         fired && rolling == prior_rolling && (index != old_index || entry == old_entry))) &&
        (pads[0] ? grant == 0 : grant == (prior_select ? 4'b0 : {prior_grant[2:0],1'b1})) &&
        (release_pipe == expected_release) &&
        (!completed || (!in_frame && !enables[3])) &&
        (!(recover && !grant[3]) || !oe[3]) &&
        (!auto_cut || (busy && !fault && enables == 0 && pc == {1'b0,recovery_pc} && !in_frame)) &&
        (must_release & enables) == 0 && (must_pull & enables) == must_pull &&
        length == expected_length && pending == expected_pending &&
        used == expected_used && overflow == expected_overflow && entry_ok &&
        misses == expected_misses && retry_limit == expected_limit &&
        (!accepted || (busy && !fault && pc == old_pc + 6'd1 &&
                       elapsed == 0 && event_hi == 0)) &&
        (!hold_wait || (busy && !fault && pc == old_pc &&
                        {event_hi, elapsed} == old_timer + 20'd1)) &&
        (!retry || (busy && !fault && pc == 0 && elapsed == 0 && event_hi == 0)) &&
        (!stop_wait || (!busy && fault && oe == 0));
"""

PREP = """
read_verilog lane.v
prep -top rohen_pin_engine
async2sync
memory_map
opt
"""

# Base establishes both invariants after a reset clock. For the step, SAT may
# choose any prior state satisfying the named invariant, including any RAM.
CHECKS = {
    "reset": "-set-at 1 rst_n 0 -set-at 2 rst_n 1 -prove safe 1 -prove confined 1",
    "safety induction": "-set-at 1 safe 1 -prove safe 1",
    "direction induction": "-set-at 1 confined 1 -set-at 1 legal 1 -set-at 2 stable 1 -prove confined 1",
    "wait, log, trigger and output transitions": "-set rst_n 1 -set-at 1 safe 1 -prove transition_ok 1",
}

# A concrete reachable witness: reset, write WAIT_STOP for pin 0 low with a
# one-sample budget, start, execute on a low input, inspect the result.
WITNESS = """
-set rst_n 1 -set-at 1 rst_n 0 -set active 1 -set abort_run 0
-set load_reset 0 -set write 0 -set-at 2 write 1 -set word 24'h210000
-set start 0 -set-at 3 start 1 -set pads 0
-prove transition_ok 1 -show busy -show fault
"""


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"Update the proof harness for the new RTL near {old!r}")
    return source.replace(old, new)


def instrument() -> str:
    source = (ROOT / "src/project.v").read_text(encoding="utf-8")
    name = "module rohen_pin_engine ("
    body = source.split(name)[1].split("endmodule")[0]
    header, logic = body.split(");", 1)
    return name + header + PORTS + ");" + logic + MONITORS + "\nendmodule\n"


def run(work: Path, source: str, script: str) -> str:
    (work / "lane.v").write_text(source, encoding="utf-8")
    (work / "proof.ys").write_text(PREP + script, encoding="utf-8")
    result = subprocess.run(["yosys", "-Q", "-s", "proof.ys"], cwd=work, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    if result.returncode:
        raise RuntimeError(result.stdout[-3500:])
    return result.stdout


def main() -> None:
    lane = instrument()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        script = "".join(f"sat -seq 2 -verify -prove-skip 1 {case}\n" for case in CHECKS.values())
        witness = "sat -seq 5 -prove-skip 4 " + " ".join(WITNESS.split())
        report = run(work, lane, script + witness + " -verify\n")
        if report.count("SUCCESS!") != len(CHECKS) + 1:
            raise RuntimeError(report[-2000:])
        for name in CHECKS:
            print(f"PASS {name}")
        # BREAK only the scratch copy. A high-priority timeout now steals
        # the final sample. Require a counterexample to the same assertion.
        mutant = replace_once(lane, "else if (timeout_now) begin", "else if (last) begin")
        report = run(work, mutant, witness + " -falsify\n")
        if "model found: FAIL!" not in report:
            raise RuntimeError(report[-2000:])
        print("PASS final-sample witness on original RTL and counterexample on mutant")
        mutant = replace_once(lane, "(!recover || grant[3])", "(!recover || grant[2])")
        step = CHECKS["wait, log, trigger and output transitions"]
        report = run(work, mutant, f"sat -seq 2 -prove-skip 1 -falsify {step}\n")
        assert "model found: FAIL!" in report
        mutant = replace_once(lane, "in_frame && released", "in_frame && sample[0]")
        report = run(work, mutant, f"sat -seq 2 -prove-skip 1 -falsify {step}\n")
        assert "model found: FAIL!" in report
        print("PASS counterexample for dropping captured deselection")
        print("PASS recovery, freeze and early re-enable counterexample")


if __name__ == "__main__":
    main()
