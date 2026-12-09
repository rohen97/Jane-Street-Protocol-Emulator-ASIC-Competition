`timescale 1ns/1ps
module smoke;
reg clk=0, rst=0;
reg [7:0] cmd=0, data=0;
wire [7:0] out;
tt_um_rohen_engine dut(.clk(clk),.rst_n(rst),.ena(1'b1),.ui_in(cmd),.uio_in(data),.uo_out(out));
task tick; begin #10 clk=1; #10 clk=0; end endtask
task write_word(input integer addr,input integer word); begin cmd=16+addr; data=word; tick; end endtask
task start; begin cmd=32; data=0; tick; cmd=0; end endtask
reg [7:0] uart_image[0:10];
string uart_file;
task uart(input [7:0] payload,input integer period);
reg [9:0] frame;
integer i,j;
begin
 frame={1'b1,payload,1'b0};
 if (payload == 166 && $value$plusargs("UART_HEX=%s",uart_file)) begin
   $readmemh(uart_file,uart_image);
   for(i=0;i<11;i=i+1) write_word(i,uart_image[i]);
 end else begin
   for(i=0;i<10;i=i+1) write_word(i,64*frame[i]+period-1);
   write_word(10,192);
 end
 start;
 for(i=0;i<10;i=i+1) for(j=0;j<period;j=j+1) begin
 tick; if(out !== (2+frame[i])) $fatal(1,"UART mismatch");
 end
 tick; if(out!==1) $fatal;
end endtask
task reactive(input integer arrival);
integer i,stamp;
begin
 write_word(0,133); write_word(1,0); write_word(2,192); start;
 for(i=0;i<(arrival<0?6:arrival+3);i=i+1) begin data=(arrival>=0 && i>=arrival); tick; end
 if(out!==(arrival<0?5:11)) $fatal(1,"status");
 cmd=128; #1; stamp=out[7:4];
 cmd=129; #1; stamp=stamp+(out[7:4]<<4);
 if(stamp!==(arrival<0?5:arrival+2)) $fatal(1,"timestamp");
 cmd=0; tick; if(out!==(arrival<0?5:10)) $fatal(1,"response"); tick;
end endtask
initial begin tick; rst=1; uart(166,8); uart(57,13); reactive(1); reactive(3); reactive(-1); $display("PASS two UART frames; early, deadline and timeout"); $finish; end
endmodule
