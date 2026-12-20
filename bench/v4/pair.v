// Each DUT has separate input and output buses. Both see the same peripheral.
module pair(input clk, rst_n, input [7:0] ui2, ui3, pads,
    output [7:0] d2, d3, oe2, oe3);
  wire [7:0] s2, s3;
  frozen_v2 a(.clk(clk),.ena(1'b1),.rst_n(rst_n),.ui_in(ui2),.uo_out(s2),
    .uio_in(pads),.uio_out(d2),.uio_oe(oe2));
  tt_um_rohen_engine b(.clk(clk),.ena(1'b1),.rst_n(rst_n),.ui_in(ui3),.uo_out(s3),
    .uio_in(pads),.uio_out(d3),.uio_oe(oe3));
endmodule
