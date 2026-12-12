// A 16-word sequencer. Each instruction drives a pin, waits for a level or halts.
// Host commands and the timestamp read protocol are documented in docs/info.md.
module tt_um_rohen_engine (
    input  [7:0] ui_in,
    input  [7:0] uio_in,
    output [7:0] uo_out,
    output [7:0] uio_out,
    output [7:0] uio_oe,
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
    assign uio_out = 8'h00;
    assign uio_oe  = 8'h00;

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
