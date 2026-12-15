`timescale 1ns/1ps
// Three fixture settings: isolated pin groups, paired like-numbered pins,
// and an independent SPI controller on A. Idle pulls are CS/CLK high, data low.
module v2_paired;
    reg clk = 0, reset_n = 0, ena = 1;
    reg [7:0] command = 0;
    wire [7:0] state, out, oe;
    integer fixture = 0;
    reg [2:0] peer = 3'b011;
    wire [7:0] solo = (out & oe) | (8'h33 & ~oe);
    wire [3:0] bus = (out[7:4] & oe[7:4]) | (out[3:0] & oe[3:0])
                   | (4'h3 & ~(oe[7:4] | oe[3:0]));
    wire [7:0] pins = fixture == 1 ? {bus, bus} :
                      fixture == 2 ? {solo[7:3], peer} : solo;
    tt_um_rohen_engine chip(.clk(clk), .rst_n(reset_n), .ena(ena),
        .ui_in(command), .uo_out(state), .uio_in(pins), .uio_out(out), .uio_oe(oe));

    task tick;
        begin
            #10 clk = 1;
            #10 clk = 0;
            if (fixture == 1 && (oe[7:4] & oe[3:0]) !== 0) $fatal(1, "contention");
            if (fixture == 2 && oe[2:0] !== 0) $fatal(1, "controller contention");
            if ((^oe === 1'bx) || (^pins === 1'bx)) $fatal(1, "unknown pin state");
        end
    endtask

    task send(input [7:0] value);
        begin command = value; tick; end
    endtask

    task put_word(input [23:0] word);
        integer j;
        begin
            for (j = 5; j >= 0; j = j-1) begin
                send(8'h50 | ((word >> (4*j)) & 15));
                if (oe !== 0) $fatal(1, "active during load");
            end
        end
    endtask

    integer f;
    task load(input integer bank, input integer size);
        integer i;
        reg [23:0] word;
        begin
            send(8'h40 + bank);
            for (i = 0; i < size; i = i+1) begin
                if ($fscanf(f, "%h", word) != 1) $fatal(1, "short program");
                put_word(word);
            end
        end
    endtask

    // 492 ns changes the alignment with the 20 ns engine every half-cycle.
    // Odd starting offsets prevent an input transition on an engine edge.
    // The peer samples the actual MISO pin, independently of the event log.
    task external_transfer(input [1:0] mode, input integer phase);
        integer n;
        reg [7:0] request, response;
        begin
            request = 8'h96;
            response = 0;
            #(620 + phase);
            peer[0] = 0;
            for (n = 7; n >= 0; n = n-1) begin
                if (!mode[0]) peer[2] = request[n];
                #492 peer[1] = !mode[1];
                if (mode[0]) peer[2] = request[n];
                else begin
                    if (oe[3] !== 1) $fatal(1, "no MISO at leading edge");
                    response[n] = pins[3];
                end
                #492 peer[1] = mode[1];
                if (mode[0]) begin
                    if (oe[3] !== 1) $fatal(1, "no MISO at trailing edge");
                    response[n] = pins[3];
                end
            end
            #492 peer[0] = 1;
            if (response !== 8'hb2) $fatal(1, "wrong MISO %02x", response);
        end
    endtask

    task observe;
        integer t;
        reg [15:0] prev;
        begin
            prev = 16'hffff;
            for (t = 0; t < 6000 && state[1:0] !== 0; t = t+1) begin
                tick;
                if (prev !== {oe,pins}) $display("P %0d %02x %02x", t, oe, pins);
                prev = {oe,pins};
            end
            if (t >= 6000 || oe !== 0 || state !== 8'ha0) $fatal(1, "did not release");
        end
    endtask

    task read_events(input integer bank);
        integer e;
        reg [39:0] entry;
        reg [7:0] flags;
        begin
            send(128 + 32*bank); send(8'hc5); flags = state;
            $display("S %0d %02x", bank, flags);
            for (e = 0; e < flags[5:0]; e = e+1) begin
                send(128 + 32*bank + e);
                send(8'hc0); entry[7:0] = state;
                send(8'hc1); entry[15:8] = state;
                send(8'hc2); entry[23:16] = state;
                send(8'hc3); entry[31:24] = state;
                send(8'hc4); entry[39:32] = state;
                $display("E %0d %0d %02x %04x", bank, entry[39:24], entry[23:16], entry[15:0]);
            end
        end
    endtask

    // This check is independent of which case happened to end a batch.
    task shutdown;
        begin
            fixture = 0;
            send(8'h40); put_word(24'h11000f); put_word(0);
            send(8'h41); put_word(24'h11000f); put_word(0);
            send(8'h4a); send(0);
            if (oe !== 8'h11) $fatal(1, "restart");
            send(8'h4b);
            if (oe !== 0) $fatal(1, "abort did not release");
            send(8'h4a); send(0);
            if (oe !== 8'h11) $fatal(1, "restart after abort");
            ena = 0; #2; if (oe !== 0) $fatal(1, "deselect");
            tick; ena = 1; send(8'h4e);
            send(8'h40); put_word(24'h11000f); put_word(0);
            send(8'h4a); send(0);
            if (oe !== 8'h01) $fatal(1, "restart after deselect");
            reset_n = 0; #2; if (oe !== 0) $fatal(1, "asynchronous reset");
            $display("SAFE");
        end
    endtask

    integer number, a, b, mode, phase;
    initial begin
        f = $fopen("vectors.txt", "r");
        if (!f) $fatal(1, "missing vectors");
        tick; reset_n = 1; send(8'h4e);
        while ($fscanf(f,"%d %d %d %d %d %d",number,fixture,a,b,mode,phase) == 6) begin
            $display("CASE %0d", number);
            peer = {1'b0, mode[1], 1'b1};
            load(0,a); load(1,b);
            repeat (3) send(0);
            send(8'h4a);
            command = 0; // The host stays idle until both programs stop.
            fork
                if (fixture == 2) external_transfer(mode[1:0],phase);
                observe;
            join
            read_events(0);
            read_events(1);
        end
        $fclose(f);
        shutdown;
        $finish;
    end
endmodule
