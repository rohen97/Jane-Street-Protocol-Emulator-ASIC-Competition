`timescale 1ns/1ps
module bench;
reg clk=0, rst=0;
reg [7:0] ui=0,pads=0;
wire [7:0] status,out,oe;
tt_um_rohen_engine dut(ui,pads,status,out,oe,1'b1,clk,rst);
always #10 clk=~clk;
integer ns,p,u,i;
initial begin
 #20; rst=1;
 while($fscanf(32'h80000000,"%d %d %d",ns,p,u)==3) begin
  if(ns==0) $display("%0d %0d %0d",oe,out,status);
  else begin pads<=p;ui<=u; #(ns); end
 end
 $finish;
end
endmodule
