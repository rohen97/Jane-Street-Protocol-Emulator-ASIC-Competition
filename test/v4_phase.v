`timescale 1ps/1ps
// One stimulus unit is 1250 ps. Observe MISO after each pin/clock event.
module v4_phase;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0, pads=33;
    wire [7:0] drive,enable,status;
    tt_um_rohen_engine chip(.clk(clk),.ena(1'b1),.rst_n(rst_n),.ui_in(cmd),
        .uo_out(status),.uio_in(pads),.uio_out(drive),.uio_oe(enable));
    integer f,id,size,n,x,t,next_time,bus,expect_pin;
    task tick;
        begin #10000 clk=1; #10000 clk=0; end
    endtask
    initial begin
        f=$fopen("phase.txt","r");
        if(!f) $fatal(1,"stimulus");
        while($fscanf(f,"%d%d%d",id,size,n)==3) begin
            pads=33;cmd=0;rst_n=0;tick;rst_n=1;
            repeat(size) begin
                if($fscanf(f,"%d",x)!=1) $fatal(1,"image");
                cmd=x;tick;
            end
            t=0;
            repeat(n) begin
                if($fscanf(f,"%d%d%d",next_time,bus,expect_pin)!=3) $fatal(1,"wave");
                #((next_time-t)*1250);
                t=next_time;
                pads=bus;
                if((t%16)==8) clk=1;
                if((t%16)==0) clk=0;
                #1;
                if((enable[3] ? {1'b0,drive[3]} : 2'd2)!==expect_pin[1:0])
                    $fatal(1,"id %d t %d",id,t);
                #1249;
                t=t+1;
            end
            #10000 clk=0;
        end
        $finish;
    end
endmodule
