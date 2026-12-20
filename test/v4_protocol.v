`timescale 1ns/1ps
// A0 and B0 share a wired-AND net on the ROM fixture. No hierarchical probes.
module v4_protocol;
    reg clk=0, rst_n=0, external_low=0;
    reg [7:0] cmd=0;
    wire [7:0] out,oe,status;
    wire line=!(external_low || oe[0] || oe[4]);
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in({8{line}}),.uio_out(out),.uio_oe(oe));
    integer fd,n,v,steps,k,duration,peer,test_id,bank,idx,j,used,rate;
    task tick;
        begin
            #(rate) clk=1; #(rate) clk=0;
            if (rst_n && ((oe&out)!==0 || (oe&8'hee)!==0 || oe===8'h11))
                $fatal(1,"unsafe drive");
        end
    endtask
    initial begin
        fd=$fopen("inputs.txt","r");
        if(!fd) $fatal(1,"test file missing");
        while($fscanf(fd,"%d%d%d",test_id,rate,n)==3) begin
            $display("RUN %0d",test_id);
            external_low=0; rst_n=0; cmd=0; tick; rst_n=1;
            repeat(n) begin
                if($fscanf(fd,"%h",v)!=1) $fatal(1,"image");
                cmd=v; tick;
            end
            if($fscanf(fd,"%d",steps)!=1) $fatal(1,"steps");
            k=0;
            repeat(steps) begin
                if($fscanf(fd,"%d%d",peer,duration)!=2) $fatal(1,"stimulus");
                external_low=peer;
                repeat(duration) begin
                    tick;
                    if(oe) $display("DRIVE %0d %0d",k,oe);
                    k=k+1;
                end
            end
            $display("BUSY %0d",status[1:0]);
            cmd=75; tick;
            for(bank=0;bank<2;bank=bank+1) begin
                cmd=128+32*bank; tick;
                cmd=197; tick; used=status[4:0];
                $display("FLAGS %0d %0d",bank,status);
                for(idx=0;idx<used;idx=idx+1) begin
                    cmd=128+32*bank+idx; tick;
                    cmd=192; tick; j=status;
                    cmd=194; tick; $display("EVENT %0d %0d %0d",bank,status,j);
                end
            end
        end
        $finish;
    end
endmodule
