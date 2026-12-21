
`timescale 1ns/1ps
module probe;
  reg clk=0,rst_n=0; reg [7:0] cmd=0,external_pins=33;
  wire [7:0] d,oe,status;
  tt_um_rohen_engine u(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),.uio_in(external_pins),
                       .uio_out(d),.uio_oe(oe),.uo_out(status));
  task tick; begin #10 clk=1; #10 clk=0;end endtask
  task send(input [7:0] val);begin cmd=val;tick;end endtask
  integer f,size,i,j,n,m,pins,sample,dur,c,violations,marks;
  reg [15:0] val;
  initial begin
    f=$fopen("in.txt","r");
    while($fscanf(f,"%d%d",c,size)==2) begin
      rst_n=0;external_pins=33;send(0);rst_n=1;
      repeat(size) begin if($fscanf(f,"%d",i)!=1)$fatal;send(i);end
      if($fscanf(f,"%d",n)!=1)$fatal;
      violations=0;marks=0;val=0;
      $write("CASE %d",c);
      repeat(n) begin
        if($fscanf(f,"%d%d%d",pins,dur,sample)!=3)$fatal;
        if(sample==2)val=0;
        if(sample==1)val={val[14:0],(oe[3]===1'b1 ? d[3] : 1'bx)};
        if(sample==4)begin
           external_pins=33;#1;if(oe[3]!==0)violations=violations+1;
           #4;external_pins=pins;#1;if(oe[3]!==0)violations=violations+1;
           #4;clk=1;#10;clk=0;dur=dur-1;sample=2;val=0;
        end
        external_pins=pins;
        repeat(dur)begin
          #1;
          if(sample==2 && oe[3]!==0)violations=violations+1;
          #9;clk=1;#10;clk=0;
          if(oe[4]&&d[4])marks=marks+1;
        end
        if(sample==3)$write(" reply=%04h",val);
      end
      $write(" busy=%b early=%0d triggerTicks=%0d",status[1:0],violations,marks);
      send(75);send(128);send(197);
      m=status&31;
      $write(" flagsA=%02h",status);
      send(199);
      $write(" cursor=%02h tags=",status);
      for(j=0;j<m;j=j+1) begin send(128+j);send(194);$write("%02h,",status);end
      $display("");
    end
    $finish;
  end
endmodule
