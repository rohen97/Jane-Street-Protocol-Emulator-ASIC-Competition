`timescale 1ns/1ps
// Compile only in the VPI replay, never as a design source.
module tt_um_rohen_engine(input clk, ena, rst_n, input [7:0] ui_in, uio_in,
                           output [7:0] uo_out, uio_out, uio_oe);
  reg [23:0] pins;
  always @(clk or ena or rst_n or ui_in or uio_in)
    pins <= $mapped_pins({clk,ena,rst_n,ui_in,uio_in});
  assign {uo_out,uio_out,uio_oe}=pins;
endmodule
