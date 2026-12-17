`timescale 1ns/1ps
// Drive runs of constant external levels. Observe public pins only.
module three_way;
    integer quiet;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0, peer=33;
    wire [7:0] status, data, oe;
    wire [7:0] pins=(data & oe) | (peer & ~oe);
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in(pins),.uio_out(data),.uio_oe(oe));
    integer fd,size,segments,t,v,j,runlen,number;
    task tick;
        begin #10 clk=1; #10 clk=0; end
    endtask
    task send(input [7:0] x);
        begin cmd=x; tick; end
    endtask
    initial begin
        fd=$fopen("scenarios.txt","r");
        if(!fd) $fatal(1,"missing input");
        number=0;
        while($fscanf(fd,"%d",size)==1) begin
            $display("RUN %0d",number); number=number+1;
            rst_n=0; peer=33; send(0); rst_n=1;
            repeat(size) begin
                if($fscanf(fd,"%h",v)!=1) $fatal(1,"image");
                send(v);
            end
            if($fscanf(fd,"%d",segments)!=1) $fatal(1,"segments");
            t=1; quiet=1;
            repeat(segments) begin
                if($fscanf(fd,"%d%d",v,runlen)!=2) $fatal(1,"bad run");
                if(v[3]) $display("BIT %d",oe[3]?data[3]:2);
                if(v[5] && oe[3]!==1) $fatal(1,"inactive before cut");
                peer={2'b0,v[0],2'b0,v[2:0]};
                for(j=0;j<runlen;j=j+1) begin
                    #1;
                    if(v[0] && oe[3]!==0) $fatal(1,"release");
                    if(v[4] && oe[3]) quiet=0;
                    #9 clk=1; #10 clk=0;
                    if(v[4] && oe[3]) quiet=0;
                    if(^pins===1'bx || ^oe===1'bx || cmd!==0) $fatal(1,"pins");
                end
            end
            $display("QUIET %0d",quiet);
            send(75); send(128); send(197);
            $display("FAULT %0d",status[6]);
        end
        $finish;
    end
endmodule
