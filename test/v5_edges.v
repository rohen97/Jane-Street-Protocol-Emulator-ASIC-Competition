`timescale 1ps/1ps
// Independent SPI controller. Score each bit before its rising serial edge.
// Check MISO ownership continuously from deselection through the next command.
module v5_edges;
    reg clk=0, rst_n=0, quiet=0;
    reg [7:0] cmd=0, pads=33;
    wire [7:0] status, data, oe;
    tt_um_rohen_engine dut(.clk(clk), .ena(1'b1), .rst_n(rst_n), .ui_in(cmd),
        .uo_out(status), .uio_in(pads), .uio_out(data), .uio_oe(oe));
    always #10000 clk=~clk;
    integer fd, n, j, gap, phase, stop, word, cut, half, final_half, runs=0;
    always @(oe or quiet)
        if (quiet && oe[3]!==0) $fatal(1,"stale MISO trial %d at %0t",runs,$time);

    task transfer(input integer bits, input integer width);
        integer b;
        begin
            for(b=0;b<8+bits;b=b+1) begin
                if(b==8) quiet=0;
                pads=b<8 ? ((8'h25>>(7-b)) & 1)<<2 : 0;
                #(20000*width);
                if(b>=8 && (oe[3]!==1 || data[3]!==word[23-b]))
                    $fatal(1,"bad bit trial %d bit %d",runs,b);
                pads[1]=1;
                #(20000*width);
            end
        end
    endtask
    initial begin
        fd=$fopen("edges.txt","r");
        if(!fd) $fatal(1,"stimulus");
        while($fscanf(fd,"%d",n)==1) begin
            rst_n=0; cmd=0; pads=33;
            repeat(2) @(negedge clk);
            rst_n=1;
            for(j=0;j<n;j=j+1) begin
                if($fscanf(fd,"%h",cmd)!=1) $fatal(1,"image");
                @(negedge clk);
            end
            if($fscanf(fd,"%d%d%d%d%d%d%d",gap,phase,stop,word,cut,half,final_half)!=7)
                $fatal(1,"parameters");
            if(cmd!==0) $fatal(1,"host active");
            #180000; transfer(cut,half);
            pads=stop;
            #(140000+phase);
            if(oe[3]!==1) $fatal(1,"no driver to interrupt");
            pads=33+stop; #1; quiet=1;
            #(gap-1); transfer(16,final_half);
            pads=33; #1; quiet=1;
            #159999; quiet=0;
            if(status[1:0]!==3) $fatal(1,"responder stopped");
            runs=runs+1;
        end
        $display("PASS %0d independent SPI",runs);
        $finish;
    end
endmodule
