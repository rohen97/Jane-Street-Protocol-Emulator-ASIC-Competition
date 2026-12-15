`timescale 1ns/1ps
// A peer timed in nanoseconds drives an inverted SENT input. It never
// waits for, or uses, an engine output. Receiver clock is fixed at 640 ns.
module sent_clock;
  reg clk = 0, rst_n = 0, recording = 0;
  reg [7:0] cmd = 0, data = 0;
  wire [7:0] status;
  integer file_id, index, tick_ns, phase_ns, i, width [0:7];
  integer reads, strobes;
  reg [3:0] low_half;
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(cmd), .uio_in(data), .uo_out(status));
  always #320 clk = ~clk;

  // Timeouts can overwrite the stamp between pulses. Only a low strobe
  // requests a read. Sample one half on each of its two clocks.
  always @(posedge clk) begin
    #80;
    if (recording) begin
      if (status[1] !== 1 || ^status === 1'bx) $fatal(1, "engine stopped");
      if (!status[0]) begin
        if (status[3:2] !== 2 || reads >= 2) $fatal(1, "bad capture strobe");
        cmd = reads == 0 ? 8'h80 : 8'h81;
        #120;
        if (^status === 1'bx) $fatal(1, "unknown stamp");
        if (reads == 0) low_half = status[7:4];
        else begin
          $write(" %0d", {status[7:4], low_half});
          strobes = strobes + 1;
        end
        reads = reads + 1;
        cmd = 0;
      end else begin
        if (reads == 1) $fatal(1, "incomplete read");
        reads = 0;
      end
    end
  end

  initial begin
    file_id = $fopen("clock.txt", "r");
    if (!file_id) $fatal(1, "missing cases");
    @(negedge clk);
    rst_n = 1;
    for (i = 0; i < 16; i = i + 1) begin
      if ($fscanf(file_id, "%h", data) != 1) $fatal(1, "short image");
      cmd = 16 + i;
      @(negedge clk);
    end
    while ($fscanf(file_id, "%d %d %d", index, tick_ns, phase_ns) == 3) begin
      for (i = 0; i < 8; i = i + 1)
        if ($fscanf(file_id, "%d", width[i]) != 1) $fatal(1, "short frame");
      rst_n = 0;
      cmd = 0;
      data = 0;
      @(negedge clk);
      rst_n = 1;
      repeat (2) @(negedge clk);
      cmd = 8'h30;
      @(negedge clk);
      cmd = 0;
      reads = 0;
      strobes = 0;
      recording = 1;
      $write("CASE %0d", index);
      #(phase_ns);
      for (i = 0; i < 8; i = i + 1) begin
        data = 1;
        #(5 * tick_ns) data = 0;
        #((width[i] - 5) * tick_ns);
      end
      data = 1;
      #(5 * tick_ns) data = 0;
      // In retry mode a disconnected line needs an external watchdog.
      repeat (120) @(negedge clk);
      if (strobes != 9 || status !== 7) $fatal(1, "lost edge or idle verdict");
      recording = 0;
      $display("");
    end
    $fclose(file_id);
    $finish;
  end
endmodule
