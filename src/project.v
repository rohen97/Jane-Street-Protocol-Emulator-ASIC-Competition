module tt_um_rohen_engine(input [7:0] ui_in,uio_in, output [7:0] uo_out,uio_out,uio_oe,input ena,clk,rst_n);
// Halted: ui[7:4]=1 writes uio byte at ui[3:0]; 2 starts.
// Instructions: 00xxxxxx drive low, 01xxxxxx drive high, for x+1 cycles.
// 10xxxxxx wait for synchronized input high up to x+1 samples.
// Success captures elapsed run cycles and continues; timeout captures and halts.
// 11xxxxxx halts. Port uo shows timestamp when ui[7], otherwise status.
reg [7:0] program_ram [0:15];
reg [3:0] pc;
reg [5:0] elapsed;
reg [7:0] ticks,stamp;
reg running,tx,timeout_flag,matched,meta,sample;
wire [7:0] instruction = program_ram[pc];
wire at_deadline = elapsed == instruction[5:0];
wire wait_match = instruction[7:6] == 2'b10 && sample;
assign uo_out = ui_in[7] ? stamp : {4'b0,matched,timeout_flag,running,tx};
assign uio_out=0;
assign uio_oe=0;
always @(posedge clk) begin
  // Count only while this instruction continues. Idle clocks clear the
  // counter, including the edge that starts a newly loaded program.
  if (rst_n && ena && running && !at_deadline && !wait_match)
    elapsed <= elapsed + 1'b1;
  else
    elapsed <= 0;
  meta <= uio_in[0];
  sample <= meta;
  if (!rst_n || !ena) begin
    pc<=0; ticks<=0; stamp<=0;
    running<=0; tx<=1; timeout_flag<=0; matched<=0;
    meta<=0; sample<=0;
  end else if (!running) begin
    if (ui_in[7:4]==1) program_ram[ui_in[3:0]] <= uio_in;
    if (ui_in[7:4]==2) begin
      running<=1; pc<=0; ticks<=0;
      timeout_flag<=0; matched<=0; stamp<=0;
    end
  end else begin
    ticks<=ticks+1'b1;
    case(instruction[7:6])
      0,1: begin
        tx<=instruction[6];
        if(at_deadline) pc<=pc+1'b1;
      end
      2: if(sample || at_deadline) begin
        stamp<=ticks; matched<=sample; timeout_flag<=!sample;
        pc<=pc+1'b1;
        if(!sample) running<=0;
      end
      default: begin running<=0; tx<=1; end
    endcase
  end
end
endmodule
