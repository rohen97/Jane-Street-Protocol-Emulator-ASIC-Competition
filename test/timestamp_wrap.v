`timescale 1ns/1ps
module timestamp_wrap;
  reg clk = 0, rst_n = 0;
  reg [7:0] command = 0, data = 0;
  wire [7:0] observed;
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
                         .ui_in(command), .uio_in(data), .uo_out(observed));

  task tick; begin #10 clk = 1; #10 clk = 0; end endtask
  integer address, cycle;

  initial begin
    tick;
    rst_n = 1;
    // Four 64-cycle drives, ten 1-cycle drives, WAIT for 3 samples, HALT.
    // This image reaches address 15 and passes the 8-bit timestamp rollover.
    for (address = 0; address < 16; address = address + 1) begin
      command = 16 + address;
      if (address < 4) data = 63;
      else if (address < 14) data = 64;
      else if (address == 14) data = 130;
      else data = 192;
      tick;
    end
    command = 32;
    data = 0;
    tick;
    command = 0;
    for (cycle = 0; cycle < 269; cycle = cycle + 1) begin
      // A write command during execution must leave the HALT word intact.
      command = (cycle == 5) ? 31 : 0;
      data = (cycle >= 266) ? 1 : 0;
      tick;
      if (cycle < 256 && observed !== 2) $fatal(1, "low drive at %d", cycle);
      if (cycle >= 256 && cycle < 268 && observed !== 3)
        $fatal(1, "high drive or wait at %d", cycle);
    end
    if (observed !== 11) $fatal(1, "final-sample match");
    command = 128;
    #1;
    if (observed !== 8'hcb) $fatal(1, "expected timestamp low nibble C and match status");
    command = 129;
    #1;
    if (observed !== 8'h0b) $fatal(1, "expected timestamp high nibble 0 and match status");
    command = 0;
    tick;
    if (observed !== 9) $fatal(1, "HALT at address 15");
    $display("PASS timestamp rollover, final address and loader lockout");
    $finish;
  end
endmodule
