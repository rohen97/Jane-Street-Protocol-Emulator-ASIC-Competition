`timescale 1ns/1ps
// One instance plays both roles, separated by a reset and a program load.
// Only this fixture stores the wire trace and inverts it for WAIT_HIGH.
module sent_replay;
  reg clk = 0, rst_n = 0;
  reg [7:0] cmd = 0, data = 0;
  wire [7:0] status;
  reg trace [0:511];
  integer images, ticks, stretch, i, index;
  reg [3:0] low_half;
  integer strobe_ticks;
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(cmd), .uio_in(data), .uo_out(status));

  task tick;
    begin
      #2000 clk = 1;
      #2000 clk = 0;
    end
  endtask

  task load_and_start;
    integer address;
    begin
      rst_n = 0;
      cmd = 0;
      tick;
      rst_n = 1;
      for (address = 0; address < 16; address = address + 1) begin
        if ($fscanf(images, "%h", data) != 1) $fatal(1, "short image");
        cmd = 16 + address;
        tick;
      end
      cmd = 0;
      data = 0;
      repeat (2) tick;
      cmd = 8'h20;
      tick;
      cmd = 0;
    end
  endtask

  task replay(input level);
    begin
      data = {7'd0, ~level};
      // One read per clock while the strobe is low. The added delays
      // are inside the 4 us period and do not pause the engine.
      #2000 clk = 1;
      #1000;
      if (status[2:1] !== 2'b01) $fatal(1, "early timeout");
      if (status[0] === 0) begin
        if (status[3] !== 1 || strobe_ticks > 1) $fatal(1, "bad strobe");
        cmd = strobe_ticks == 0 ? 8'h80 : 8'h81;
        #500;
        if (status[3:0] !== 10 || ^status === 1'bx) $fatal(1, "bad read");
        if (strobe_ticks == 0) low_half = status[7:4];
        else $write(" %0d", {status[7:4], low_half});
        strobe_ticks = strobe_ticks + 1;
        cmd = 0;
      end else begin
        #500;
        if (strobe_ticks == 1) $fatal(1, "short strobe");
        strobe_ticks = 0;
      end
      #500 clk = 0;
    end
  endtask

  initial begin
    images = $fopen("sent.txt", "r");
    if (!images) $fatal(1, "missing input");
    while ($fscanf(images, "%d %d %d", index, ticks, stretch) == 3) begin
      if (ticks > 512) $fatal(1, "trace too long");
      load_and_start;
      $write("TX %0d ", index);
      for (i = 0; i < ticks; i = i + 1) begin
        tick;
        if (status[1] !== 1 || ^status === 1'bx) $fatal(1, "invalid TX");
        trace[i] = status[0];
        $write("%b", trace[i]);
      end
      $display("");
      load_and_start;
      strobe_ticks = 0;
      $write("RX %0d", index);
      for (i = 0; i < ticks; i = i + 1) begin
        // Optional fault. Delay just one falling edge and all later edges.
        if (i == stretch) begin
          if (trace[i-1] !== 1 || trace[i] !== 0) $fatal(1, "wrong fault site");
          replay(1'b1);
        end
        replay(trace[i]);
      end
      $display("");
      // Disconnect the peer. The next WAIT must time out and stay halted.
      data = 0;
      repeat (72) tick;
      if (status !== 5) $fatal(1, "missing timeout on idle bus");
      $display("STOP %0d", index);
    end
    $fclose(images);
    $finish;
  end
endmodule
