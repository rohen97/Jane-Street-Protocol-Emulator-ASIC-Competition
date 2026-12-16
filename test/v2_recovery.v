`timescale 1ns/1ps
module v2_recovery;
    reg clk=0, rst_n=0, cs=1, sck=0, mosi=0;
    reg [7:0] cmd=0, request=8'h25;
    wire [7:0] status, data, oe;
    wire [7:0] pins=(data & oe) | ({2'b0,cs,2'b0,mosi,sck,cs} & ~oe);
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in(pins),.uio_out(data),.uio_oe(oe));
    integer now, fd, n, gap, count, value, i, t, first, start, retry_at, pulses;
    reg [15:0] reply;
    task tick;
        begin
            #10 clk=1; #10 clk=0;
            now=now+1;
            if (rst_n && ((oe & 8'he7)!==0 || ^pins===1'bx)) $fatal(1,"pins");
        end
    endtask
    task send(input [7:0] v);
        begin cmd=v; tick; end
    endtask
    task event_at(input integer index, input [7:0] tag, input [15:0] stamp);
        integer b;
        reg [39:0] actual;
        begin
            send(index);
            for(b=0;b<5;b=b+1) begin send(192+b); actual[b*8+:8]=status; end
            if(actual!=={stamp,tag,16'b0}) $fatal(1,"log %h expected %h %h",actual,stamp,tag);
        end
    endtask
    task frame;
        begin
            start=now; cs=0; reply=0; pulses=0;
            for(t=0;t<1200;t=t+1) begin
                sck=(t%50>=25);
                mosi=t<400 ? request[7-t/50] : 0;
                if(t>=400 && t%50==25) reply={reply[14:0],pins[3]};
                tick;
                if(cmd!==0 || status[1:0]!==3 || oe[3] !== (t>=400)) $fatal(1,"frame %d tick %d",i,t);
                if(oe[4]) begin
                    if(!pins[4] || t!=1150+pulses) $fatal(1,"trigger timing");
                    pulses=pulses+1;
                end
            end
            cs=1; sck=0;
            if(reply!==((i==n)?16'h5561:16'h5560) || pulses!=((i==n)?4:0))
                $fatal(1,"frame %d reply %h pulse %d",i,reply,pulses);
        end
    endtask
    initial begin
        fd=$fopen("cases.txt","r");
        if(!fd) $fatal(1,"missing cases");
        while($fscanf(fd,"%d%d%d",n,gap,count)==3) begin
            rst_n=0; send(0); rst_n=1;
            repeat(count) begin
                if($fscanf(fd,"%h",value)!=1) $fatal(1,"image");
                send(value);
            end
            now=1; repeat(7) tick;
            for(i=1;i<=n;i=i+1) begin
                frame;
                if(^reply) begin
                    first=start+1150;
                    if(gap<0) repeat(4104) tick;
                    else begin
                        repeat(gap) tick;
                        retry_at=now;
                        i=i+1; frame;
                        if(^reply) $fatal(1,"invalid retry");
                        repeat(8) tick;
                    end
                end else repeat(26) tick;
                if(oe!==0) $fatal(1,"release");
            end
            send(75);
            send(128); send(197); if(status!==(gap<0?8'h42:8'h01)) $fatal(1,"A flags %h",status);
            send(160); send(197); if(status!==(gap<0?8'h42:8'h03)) $fatal(1,"B flags %h",status);
            event_at(128,8'ha1,first-1); event_at(160,8'hb1,first-1);
            if(gap<0) begin
                event_at(129,8'hfe,first+4150);
                event_at(161,8'hfe,first+4148);
            end
            else begin
                event_at(161,8'hb2,retry_at+3);
                event_at(162,8'hb3,retry_at+1203);
            end
            $display("RESULT %0d %0d %0d %0d",n,gap,first,gap<0?-1:retry_at-first);
        end
        // Cancel during the command. The select check must block MISO.
        send(74); cmd=0; repeat(8) tick;
        cs=0; repeat(100) tick; cs=1;
        repeat(310) begin tick; if(oe!==0) $fatal(1,"cancelled frame drove pins"); end
        send(75); send(128); send(197);
        if(status!==8'h41) $fatal(1,"cancelled request not detected");
        event_at(128,8'hfe,407);
        // Abort a response through the host interface, then verify release.
        send(74); cmd=0; repeat(8) tick;
        cs=0; repeat(500) tick;
        if(oe!==8) $fatal(1,"missing active reply");
        send(75); cs=1;
        if(oe!==0) $fatal(1,"abort left pins driven");
        $display("PASS cancellation and abort");
        $finish;
    end
endmodule
