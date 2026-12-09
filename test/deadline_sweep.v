`timescale 1ns/1ps
module deadline_sweep;
  reg clk=0, rst_n=0;
  reg [7:0] command=0, data=0;
  wire [7:0] observed;
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(command), .uio_in(data), .uo_out(observed));
  task tick; begin #10 clk=1; #10 clk=0; end endtask
  integer limit, arrival, cycle, expected, hits=0, timeouts=0;
  initial begin
    for (limit=0; limit<64; limit=limit+1)
      for (arrival=0; arrival<=limit+1; arrival=arrival+1) begin
        command=0; data=0; rst_n=0; tick; rst_n=1;
        command=16; data=128+limit; tick;
        command=17; data=192; tick;
        command=32; data=0; tick;
        command=0;
        // Two synchronizer stages precede the execution sample.
        expected=(arrival+2<=limit) ? arrival+2 : limit;
        for(cycle=0; cycle<=expected; cycle=cycle+1) begin
          data=(cycle>=arrival); tick;
          if(cycle<expected && observed!==3) $fatal(1,"premature termination");
        end
        if(arrival+2<=limit) begin
          if(observed!==11) $fatal(1,"missed match %d %d",limit,arrival);
          hits=hits+1;
        end else begin
          if(observed!==5) $fatal(1,"missed timeout %d %d",limit,arrival);
          timeouts=timeouts+1;
        end
        command=128; #1;
        if(observed[7:4]!==expected[3:0]) $fatal(1,"incorrect timestamp low nibble");
        command=129; #1;
        if(observed[7:4]!==expected[7:4]) $fatal(1,"incorrect timestamp high nibble");
      end
    $display("PASS %0d matches and %0d timeouts", hits,timeouts);
    $finish;
  end
endmodule
