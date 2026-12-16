`timescale 1ns/1ps
// Drive runs of constant external levels. Observe public pins only.
module v2_resilience;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0, peer=33;
    wire [7:0] status, data, oe;
    wire [7:0] pins=(data & oe) | (peer & ~oe);
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in(pins),.uio_out(data),.uio_oe(oe));
    integer fd,size,segments,t,v,j,runlen,bank,index,k,flags,number;
    reg [39:0] record;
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
            t=1;
            repeat(segments) begin
                if($fscanf(fd,"%d%d",v,runlen)!=2) $fatal(1,"bad run");
                if(v[3]) begin
                    if(oe[3]!==1) $fatal(1,"missing reply tick %d",t);
                    $display("BIT %0d %0d",t,data[3]);
                end
                if(v[5] && oe[3]!==1) $fatal(1,"cut without active reply");
                peer={2'b0,v[0],2'b0,v[2:0]};
                for(j=0;j<runlen;j=j+1) begin
                    #1;
                    if((v[0] || v[4]) && oe[3]!==0) $fatal(1,"stale output %d",t);
                    #9 clk=1; #10 clk=0;
                    if((v[0] || v[4]) && oe[3]!==0) $fatal(1,"reasserted %d",t);
                    if((oe & 8'he7)!==0 || ^pins===1'bx || cmd!==0) $fatal(1,"pins");
                    if(oe[4]) begin
                        if(!data[4]) $fatal(1,"pulse");
                        $display("PULSE %0d",t);
                    end
                    t=t+1;
                end
            end
            $display("BUSY %0d",status[1:0]);
            send(75);
            for(bank=0;bank<2;bank=bank+1) begin
                send(128+32*bank); send(197); flags=status; send(199);
                $display("BANK %0d %0d %0d",bank,flags,status);
                for(index=0;index<(flags & 31);index=index+1) begin
                    send(128+32*bank+index);
                    for(k=0;k<5;k=k+1) begin send(192+k); record[k*8+:8]=status; end
                    $display("LOG %0d %0d %0d",record[39:24],record[23:16],record[15:0]);
                end
            end
        end
        $finish;
    end
endmodule
