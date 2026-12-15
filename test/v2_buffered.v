`timescale 1ns/1ps
// Same asynchronous peer timing as the released SENT sweep. No inversion.
// UI stays idle for the entire frame. Read the log only after the end.
module v2_buffered;
    reg clk=0, rst_n=0;
    reg [7:0] ui=0, pads=8'hff;
    wire [7:0] uo, oe;
    tt_um_rohen_engine dut(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(ui),
                           .uio_in(pads),.uo_out(uo),.uio_oe(oe),.uio_out());
    always #320 clk = ~clk;
    always @(posedge clk) if (rst_n && oe !== 0) $fatal(1,"receiver drove bus");
    task send(input [7:0] value);
        begin ui=value; @(negedge clk); end
    endtask
    task load(input [23:0] word);
        integer d;
        begin
            for (d=5;d>=0;d=d-1) send(80+((word>>(4*d))&15));
        end
    endtask
    integer f, i, row, period_ns, phase_ns, cycles[0:7];
    reg [7:0] lo;
    initial begin
        @(negedge clk); rst_n=1;
        send(8'h4e);
        send(8'h40);
        load(24'h700009); // count nine edges
        load(24'h210fff); // wait for low, pin 0
        load(24'h900031); // mark the following tick
        load(24'h211fff); // wait for release before rearming
        load(24'h800001); // next
        load(0);
        send(8'h41); // lane B idle
        f=$fopen("peer.txt","r");
        if (!f) $fatal(1,"missing peer");
        while ($fscanf(f,"%d %d %d", row,period_ns,phase_ns)==3) begin
            for (i=0;i<8;i=i+1)
                if ($fscanf(f,"%d",cycles[i])!=1) $fatal(1,"incomplete frame");
            send(8'h4a);
            ui=0;
            #(phase_ns);
            for (i=0;i<8;i=i+1) begin
                pads[0]=0;
                #(5*period_ns) pads[0]=1;
                #((cycles[i]-5)*period_ns);
            end
            pads[0]=0;
            #(5*period_ns) pads[0]=1;
            repeat(10) @(negedge clk);
            if (uo!==8'ha0) $fatal(1,"receiver did not halt");
            send(8'h80); send(8'hc5);
            if (uo!==9) $fatal(1,"wrong count or log fault");
            $write("STAMP %0d",row);
            for (i=0;i<9;i=i+1) begin
                send(128+i); send(8'hc2);
                if (uo!==8'h31) $fatal(1,"wrong event tag");
                send(8'hc3); lo=uo; send(8'hc4);
                $write(" %0d",{uo,lo});
            end
            $display("");
        end
        $finish;
    end
endmodule
