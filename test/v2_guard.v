`timescale 1ns/1ps
module v2_guard;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0, peer=1;
    wire [7:0] status, data, oe;
    wire [7:0] pins=(data & oe) | (peer & ~oe);
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in(pins),.uio_out(data),.uio_oe(oe));
    integer fd, size, ticks, cut, v, t, events, i, a, b, c;
    task tick;
        begin #10 clk=1; #10 clk=0; end
    endtask
    task send(input [7:0] x);
        begin cmd=x; tick; end
    endtask
    task check(input integer index, input [7:0] tag, input [15:0] stamp);
        integer k;
        reg [39:0] actual;
        begin
            send(index);
            for(k=0;k<5;k=k+1) begin send(192+k); actual[8*k+:8]=status; end
            if(actual!=={stamp,tag,16'b0}) $fatal(1,"record %h expected %h %h",actual,stamp,tag);
        end
    endtask
    initial begin
        fd=$fopen("guard.txt","r");
        if(!fd) $fatal(1,"no trace");
        while($fscanf(fd,"%d",size)==1) begin
            rst_n=0; peer=33; send(0); rst_n=1;
            repeat(size) begin
                if($fscanf(fd,"%h",v)!=1) $fatal(1,"image");
                send(v);
            end
            if($fscanf(fd,"%d%d",ticks,cut)!=2) $fatal(1,"case");
            for(t=0;t<ticks;t=t+1) begin
                if($fscanf(fd,"%h",v)!=1) $fatal(1,"trace");
                if(v[6] && oe[3]!==1) $fatal(1,"not driving before CS %d",t);
                if(v[3] && {oe[3],data[3]}!=={1'b1,v[4]}) $fatal(1,"bit %d",t);
                peer={2'b0,v[0],2'b0,v[2:0]};
                #1;
                if(v[0] && oe[3]!==0) $fatal(1,"MISO held between clocks %d",t);
                #9 clk=1; #10 clk=0;
                if((oe & 8'he7)!==0 || oe[4]!==v[5] || (v[5] && !data[4]))
                    $fatal(1,"unexpected drive or pulse %d",t);
                if(v[0] && oe[3]!==0) $fatal(1,"MISO reasserted");
            end
            send(75);
            if($fscanf(fd,"%d",events)!=1) $fatal(1,"events");
            send(128); send(197);
            if(status!==(cut?65:events)) $fatal(1,"A %h",status);
            send(160); send(197);
            if(status!==3*events) $fatal(1,"B %h",status);
            for(i=0;i<events;i=i+1) begin
                if($fscanf(fd,"%d%d%d",a,b,c)!=3) $fatal(1,"records");
                check(128+i,161,a+1); check(160+3*i,177,a+1);
                check(161+3*i,178,b+1); check(162+3*i,179,c+1);
            end
            $display("PASS guard");
        end
        $finish;
    end
endmodule
