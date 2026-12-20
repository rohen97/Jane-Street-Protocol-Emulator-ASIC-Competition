// V3. See docs/info.md for the complete pin protocol.
// The existing bytecode engine is selected on reset. In dual mode the host
// loads on UI alone, leaving all eight UIO wires available to the programs.
module tt_um_rohen_engine (
    input  [7:0] ui_in,
    input  [7:0] uio_in,
    output [7:0] uo_out,
    output [7:0] uio_out,
    output [7:0] uio_oe,
    input ena, clk, rst_n
);
    reg dual;
    wire [7:0] legacy_status;
    rohen_byte_engine original(
        .clk(clk), .rst_n(rst_n), .ena(ena && !dual),
        .ui_in(ui_in), .uio_in(uio_in), .uo_out(legacy_status)
    );

    wire [1:0] busy, full, signal_peer;
    wire idle = ~|busy;
    wire active = dual && ena;
    wire leave = ui_in == 8'h4f;
    wire abort_run = ui_in == 8'h4b || leave;
    reg [15:0] ticks;
    reg [2:0] digit;
    reg [19:0] prefix;
    reg bank, loading;
    reg [1:0] invalid;
    reg [5:0] selection;
    wire [39:0] entry [0:1];
    wire [7:0] flags [0:1];
    wire [7:0] cursor [0:1];

    wire [1:0] partial = digit == 0 ? 2'b00 : (bank ? 2'b10 : 2'b01);
    wire [1:0] blocked = invalid | partial;
    wire start = active && idle && ui_in == 8'h4a && blocked == 0;
    wire select_bank = idle && ui_in[7:1] == 7'h20;
    wire nibble = idle && ui_in[7:4] == 5;
    wire commit_word = active && nibble && loading && digit == 5;
    wire [23:0] word = {prefix,ui_in[3:0]};

    // A truncated or oversized image cannot be executed. Selecting a bank
    // again invalidates its old contents and clears its loader error.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dual <= 0;
            ticks <= 0;
            digit <= 0;
            bank <= 0;
            loading <= 0;
            invalid <= 0;
            selection <= 0;
            prefix <= 0;
        end else if (!ena || leave) begin
            dual <= 0;
            digit <= 0;
            loading <= 0;
            invalid <= 0;
        end else if (!dual) begin
            if (ui_in == 8'h4e && !legacy_status[1])
                dual <= 1;
        end else begin
            if (start) begin
                ticks <= 0;
                loading <= 0;
            end else if (!idle) begin
                ticks <= ticks + 1'b1;
            end
            if (select_bank) begin
                invalid <= blocked & (ui_in[0] ? 2'b01 : 2'b10);
                bank <= ui_in[0];
                digit <= 0;
                loading <= 1;
            end else if (nibble) begin
                if (!loading || full[bank]) begin
                    invalid[bank] <= 1;
                end else begin
                    prefix <= {prefix[15:0],ui_in[3:0]};
                    digit <= digit == 5 ? 0 : digit + 1'b1;
                end
            end
            if (ui_in[7:6] == 2'b10)
                selection <= ui_in[5:0];
        end
    end

    genvar lane;
    generate for (lane = 0; lane < 2; lane = lane + 1) begin: ports
        rohen_pin_engine machine(
            .clk(clk), .rst_n(rst_n), .active(active), .abort_run(abort_run),
            .load_reset(select_bank && ui_in[0] == lane),
            .write(commit_word && bank == lane), .full(full[lane]),
            .word(word), .ticks(ticks), .start(start), .busy(busy[lane]),
            .notify_peer(signal_peer[lane]), .from_peer(signal_peer[1-lane]),
            .pads(uio_in[lane*4+:4]), .drive(uio_out[lane*4+:4]),
            .oe(uio_oe[lane*4+:4]), .index(selection[4:0]),
            .entry(entry[lane]), .flags(flags[lane]), .cursor(cursor[lane]));
    end endgenerate

    wire [39:0] selected = selection[5] ? entry[1] : entry[0];
    reg [7:0] readback;
    always @* begin
        case (ui_in)
            8'hc0: readback = selected[7:0];
            8'hc1: readback = selected[15:8];
            8'hc2: readback = selected[23:16];
            8'hc3: readback = selected[31:24];
            8'hc4: readback = selected[39:32];
            8'hc5: readback = selection[5] ? flags[1] : flags[0];
            8'hc7: readback = selection[5] ? cursor[1] : cursor[0];
            8'hc6: readback = {6'b0,blocked};
            default: readback = {6'b101000,busy};
        endcase
    end
    assign uo_out = dual ? readback : legacy_status;
endmodule

// One program bank, one four-pin group and one selectable circular or append-only log.
// The two lanes have independent write ports but use the same timebase.
module rohen_pin_engine (
    input clk, rst_n, active, abort_run, start,
    input load_reset, write, from_peer,
    input [23:0] word,
    input [15:0] ticks,
    input [3:0] pads,
    input [4:0] index,
    output full, notify_peer,
    output reg busy,
    output reg [3:0] drive,
    output [3:0] oe,
    output [39:0] entry,
    output [7:0] flags, cursor
);
    localparam [3:0] STOP=0, DRIVE=1, WAIT_STOP=2, WAIT_RETRY=3, LOAD=4,
                     OUT_BIT=5, IN_BIT=6, COUNT=7, NEXT=8, MARK=9, CAPTURE=10,
                     BRANCH=11, SIGNAL=12, WAIT_EVENT=13, CONFIGURE=14, UPDATE=15;
    reg [23:0] ram [0:31];
    reg [39:0] events [0:15];
    reg [5:0] length, pc;
    reg [4:0] used;
    reg [3:0] meta, sample, enables, open_drain;
    reg [11:0] elapsed;
    reg [7:0] event_hi, repeats, frames;
    reg guarded, recover, in_frame;
    reg [4:0] resume_pc;
    reg rolling, fired;
    reg [3:0] tail, remaining;
    wire frozen = fired && remaining == 0;
    assign cursor = {rolling,fired,frozen,1'b0,tail};
    reg [5:0] retry_limit, misses;
    reg [15:0] tx, rx;
    reg overflow, fault, pending;

    wire [23:0] ins = pc < length ? ram[pc[4:0]] : 24'h0;
    wire [3:0] op = ins[23:20];
    wire [3:0] mask = ins[19:16];
    wire [3:0] levels = ins[15:12];
    wire [1:0] pin = ins[11:10];
    wire transfer = op == IN_BIT || op == OUT_BIT;
    wire [11:0] final_tick = transfer ? {2'b00,ins[9:0]} :
                             op == UPDATE ? {4'b0,ins[7:0]} : ins[11:0];
    wire last = elapsed == final_tick && (op != WAIT_EVENT || event_hi == ins[19:12]);
    wire waiting = op == WAIT_STOP || op == WAIT_RETRY || op == WAIT_EVENT;

    // CS rising clears permission even between clocks. The first grant bit
    // stays low until the next clock. Synchronize that evidence separately
    // so a short deselection cannot disappear before AUTO sees it.
    (* async_reg = "true" *) reg [3:0] grant;
    (* async_reg = "true" *) reg [1:0] release_pipe;
    always @(posedge clk or posedge pads[0]) begin
        if (pads[0]) grant <= 0;
        else grant <= {grant[2:0],1'b1};
    end
    always @(posedge clk) release_pipe <= {release_pipe[0],!grant[0]};

    // Keep a full edge between discarding a stale word and reopening MISO.
    // Raw CS inhibits the output immediately. Only clocked data reaches AUTO.
    wire allow_reply = !pads[0] && (!recover || grant[3]);
    wire released = sample[0] || release_pipe[1];
    wire boundary = op == WAIT_STOP && mask == 1;
    wire finish_frame = recover && in_frame && boundary && levels[0];
    wire hit = op == WAIT_EVENT ? pending :
               ((sample ^ levels) & mask) == 0 || (finish_frame && released);
    // Guarded clock waits include active-low select. Deselecting mid-bit
    // ends the run even if the peripheral clock has stopped.
    wire cancelled = guarded && op == WAIT_STOP && mask == 3 && !levels[0] && sample[0];
    wire timeout_now = waiting && !hit && (last || cancelled);
    wire restart = op == WAIT_RETRY && misses < retry_limit;
    // AUTO brackets a transfer with WAIT 1 0 and WAIT 1 1. A cut
    // preempts even a long DRIVE, but a normal final release is accepted.
    wire cut = recover && ((in_frame && released && !(boundary && levels[0])) || cancelled);
    wire log_event = active && busy && !start && !abort_run && (cut || timeout_now || op == MARK);
    wire store_event = log_event && !frozen && (!used[4] || rolling);
    wire trigger_log = cut || timeout_now || (op == MARK && ins[8]);
    wire [15:0] payload = cut ? {2'b0,pc,repeats} : rx;
    wire [7:0] tag = cut ? 8'hfd : !timeout_now ? ins[7:0] : restart ? 8'hff : 8'hfe;

    // A trigger is a sticky flag. Multiple signals coalesce until consumed.
    assign notify_peer = busy && !cut && op == SIGNAL;
    assign full = length[5];
    assign entry = index < used ? events[index[3:0]] : 40'h0;
    assign flags = {overflow,fault,1'b0,used};
    wire [3:0] permit = guarded ? {allow_reply, 3'b110} : 4'hf;
    assign oe = active && busy ? (enables & permit) : 4'b0;

    // Branch on a byte, the least significant bit, a seven-bit address,
    // the most significant bit, a constant, or the last two input bits.
    wire [7:0] difference = rx[7:0] ^ ins[12:5];
    reg equal;
    always @* begin
        case (ins[18:16])
            0: equal = difference == 0;
            1: equal = !difference[0];
            2: equal = difference[7:1] == 0;
            3: equal = !difference[7];
            4: equal = 1;
            5: equal = difference[1:0] == 0;
            default: equal = 0;
        endcase
    end

    // Register both the output values and directions. In open-drain mode
    // a requested high releases the wire. UPDATE preserves selected pins.
    wire [3:0] keep = op == UPDATE ? ins[11:8] : 4'b0;
    reg [3:0] requested;
    always @* begin
        requested = levels;
        if (op == OUT_BIT) requested[pin] = tx[15];
    end
    wire [3:0] next_enable = mask & ~(open_drain & requested);
    wire [3:0] next_drive = requested & ~open_drain;

    // Only counters and control need reset. Unwritten entries are invisible.
    always @(posedge clk) begin
        if (write && !full) ram[length[4:0]] <= word;
        if (store_event) events[tail] <= {ticks,tag,payload};
    end

    // tail is a physical write index. When full it also points at the
    // oldest entry. Freeze the log, not execution, after N further events.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rolling <= 0;
            fired <= 0;
            remaining <= 0;
            tail <= 0;
        end else if (!active || (start && !abort_run)) begin
            rolling <= 0;
            fired <= 0;
            remaining <= 0;
            tail <= 0;
        end else if (busy && !abort_run) begin
            if (!cut && op == CONFIGURE && ins[19:17] == 3'b001 && !rolling) begin
                rolling <= 1;
                remaining <= ins[3:0];
            end
            if (store_event) begin
                tail <= tail + 1'b1;
                if (fired) remaining <= remaining - 1'b1;
                else if (rolling && trigger_log) fired <= 1;
            end
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            meta <= 0;
            sample <= 0;
            length <= 0;
            used <= 0;
            fault <= 0;
            overflow <= 0;
            busy <= 0;
            enables <= 0;
            drive <= 0;
            pc <= 0;
            elapsed <= 0;
            event_hi <= 0;
            repeats <= 0;
            frames <= 0;
            guarded <= 0;
            recover <= 0;
            resume_pc <= 0;
            in_frame <= 0;
            tx <= 0;
            rx <= 0;
            pending <= 0;
            open_drain <= 0;
            misses <= 0;
            retry_limit <= 63;
        end else if (!active) begin
            length <= 0;
            used <= 0;
            busy <= 0;
            enables <= 0;
            meta <= 0;
            sample <= 0;
            overflow <= 0;
            fault <= 0;
            pending <= 0;
        end else begin
            meta <= pads;
            sample <= meta;
            if (load_reset) length <= 0;
            else if (write && !full) length <= length + 1'b1;
            if (abort_run) begin
                busy <= 0;
                enables <= 0;
                pending <= 0;
            end else if (start) begin
                used <= 0;
                fault <= 0;
                overflow <= 0;
                busy <= length != 0;
                enables <= 0;
                drive <= 0;
                pc <= 0;
                elapsed <= 0;
                event_hi <= 0;
                repeats <= 0;
                frames <= 0;
                guarded <= 0;
                recover <= 0;
                resume_pc <= 0;
                in_frame <= 0;
                tx <= 0;
                rx <= 0;
                pending <= 0;
                open_drain <= 0;
                misses <= 0;
                retry_limit <= 63;
            end else if (busy) begin
                if (log_event) begin
                    if (store_event && !used[4]) used <= used + 1'b1;
                    else overflow <= 1;
                end
                // A new signal takes priority over consuming a previous one.
                pending <= from_peer || (pending && op != WAIT_EVENT);
                elapsed <= 0;
                event_hi <= 0;
                pc <= pc + 1'b1;
                if (cut) begin
                    pc <= {1'b0,resume_pc};
                    enables <= 0;
                    in_frame <= 0;
                    repeats <= 0;
                    rx <= 0;
                    tx <= 0;
                end else case (op)
                    STOP: busy <= 0;
                    DRIVE, IN_BIT, OUT_BIT, UPDATE: begin
                        enables <= (enables & keep) | (next_enable & ~keep);
                        drive <= (drive & keep) | (next_drive & ~keep);
                        if (!last) begin
                            elapsed <= elapsed + 1'b1;
                            pc <= pc;
                        end else if (op == IN_BIT) rx <= {rx[14:0],sample[pin]};
                        else if (op == OUT_BIT) tx <= {tx[14:0],1'b0};
                    end
                    WAIT_STOP, WAIT_RETRY, WAIT_EVENT: begin
                        if (recover && boundary && hit) begin
                            in_frame <= !levels[0];
                            if (levels[0]) enables[3] <= 0;
                        end
                        if (!hit && !timeout_now) begin
                            elapsed <= elapsed + 1'b1;
                            event_hi <= event_hi + {7'b0,&elapsed};
                            pc <= pc;
                        end else if (timeout_now) begin
                            if (restart) begin
                                pc <= 0;
                                misses <= misses + 1'b1;
                            end else begin
                                busy <= 0;
                                fault <= 1;
                            end
                        end
                    end
                    LOAD: tx <= ins[15:0];
                    COUNT: if (ins[8]) frames <= ins[7:0];
                           else repeats <= ins[7:0];
                    NEXT: if (ins[8]) begin
                        if (frames > 1) begin
                            pc <= {1'b0,ins[4:0]};
                            frames <= frames - 1'b1;
                        end
                    end else if (repeats > 1) begin
                        pc <= {1'b0,ins[4:0]};
                        repeats <= repeats - 1'b1;
                    end
                    MARK, SIGNAL: begin end
                    CAPTURE: rx <= {rx[14:0],sample[pin]};
                    BRANCH: if (equal ^ ins[19]) pc <= {1'b0,ins[4:0]};
                    CONFIGURE: begin
                        if (ins[19]) retry_limit <= ins[5:0];
                        else if (ins[18] || !ins[17]) begin
                            guarded <= ins[18];
                            recover <= ins[18] && ins[17];
                            in_frame <= 0;
                            resume_pc <= ins[4:0];
                            open_drain <= ins[18] ? 4'b0 : ins[3:0];
                            enables <= 0;
                            drive <= 0;
                        end
                    end
                    default: busy <= 0;
                endcase
            end
        end
    end
endmodule

// A 16-word sequencer. Each instruction drives a pin, waits for a level or halts.
// Host commands and the timestamp read protocol are documented in docs/info.md.
module rohen_byte_engine (
    input  [7:0] ui_in,
    input  [7:0] uio_in,
    output [7:0] uo_out,
    input        ena,
    input        clk,
    input        rst_n
);
    localparam [3:0] CMD_WRITE       = 4'h1,
                     CMD_START_HALT  = 4'h2,
                     CMD_START_RETRY = 4'h3;

    localparam [1:0] DRIVE_LOW  = 2'b00,
                     DRIVE_HIGH = 2'b01,
                     WAIT_HIGH  = 2'b10;

    reg [7:0] program_ram [0:15];
    reg [3:0] pc;
    reg [5:0] elapsed;       // Zero-based cycle within the instruction.
    reg [7:0] ticks, stamp;  // Run clock and most recent capture, modulo 256.
    reg running, retry_mode, tx;
    reg matched, timeout_flag;
    reg meta, sample;

    wire [3:0] command = ui_in[7:4];
    wire [7:0] instruction = program_ram[pc];
    wire [1:0] opcode = instruction[7:6];
    wire at_deadline = elapsed == instruction[5:0];
    wire wait_match = opcode == WAIT_HIGH && sample;

    // Timestamp reads must never move chip select or obscure live status.
    wire [3:0] read_data = ui_in[7] ? (ui_in[0] ? stamp[7:4] : stamp[3:0]) : 4'h0;
    assign uo_out  = {read_data, matched, timeout_flag, running, tx};

    // Reset inhibits writes and preserves the loaded program.
    always @(posedge clk) begin
        if (rst_n && ena && !running && command == CMD_WRITE)
            program_ram[ui_in[3:0]] <= uio_in;
    end

    task clear_control;
        begin
            pc           <= 4'd0;
            elapsed      <= 6'd0;
            ticks        <= 8'd0;
            stamp        <= 8'd0;
            running      <= 1'b0;
            retry_mode   <= 1'b0;
            tx           <= 1'b1;
            matched      <= 1'b0;
            timeout_flag <= 1'b0;
            meta         <= 1'b0;
            sample       <= 1'b0;
        end
    endtask

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            clear_control;
        end else if (!ena) begin
            clear_control;
        end else begin
            // Only the second synchronizer stage may influence a decision.
            meta   <= uio_in[0];
            sample <= meta;

            if (running && !at_deadline && !wait_match)
                elapsed <= elapsed + 1'b1;
            else
                elapsed <= 6'd0;

            if (!running) begin
                if (command == CMD_START_HALT || command == CMD_START_RETRY) begin
                    running      <= 1'b1;
                    retry_mode   <= command == CMD_START_RETRY;
                    pc           <= 4'd0;
                    ticks        <= 8'd0;
                    stamp        <= 8'd0;
                    matched      <= 1'b0;
                    timeout_flag <= 1'b0;
                end
            end else begin
                ticks <= ticks + 1'b1;
                case (opcode)
                    DRIVE_LOW, DRIVE_HIGH: begin
                        tx <= opcode[0];
                        if (at_deadline)
                            pc <= pc + 1'b1;
                    end

                    WAIT_HIGH: begin
                        // A high final sample wins. Capture and decide on this edge.
                        if (sample || at_deadline) begin
                            stamp        <= ticks;
                            matched      <= sample;
                            timeout_flag <= !sample;
                            if (!sample && retry_mode) begin
                                // Release immediately. The entry program sets the gap.
                                pc <= 4'd0;
                                tx <= 1'b1;
                            end else begin
                                pc <= pc + 1'b1;
                                if (!sample)
                                    running <= 1'b0;  // Hold TX for inspection.
                            end
                        end
                    end

                    default: begin  // HALT (2'b11), also idle on unknown opcodes in RTL.
                        tx      <= 1'b1;
                        running <= 1'b0;
                    end
                endcase
            end
        end
    end
endmodule
