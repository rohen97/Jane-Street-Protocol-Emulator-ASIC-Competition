`timescale 1ps/1ps
// The chip runs its real programs. External components below are behavioral.
// The 1 ps simulator grid does not measure the precision of any real board.
module v2_fine;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0;
    wire [7:0] status, data, oe;
    wire [7:0] pins=data & oe;
    tt_um_rohen_engine chip(.clk(clk), .rst_n(rst_n), .ena(1'b1), .ui_in(cmd),
        .uo_out(status), .uio_in(pins), .uio_out(data), .uio_oe(oe));
    task tick;
        begin #10000 clk=1; #10000 clk=0; end
    endtask

    // Two cascaded serial-in, parallel-out registers with separate latch.
    reg [15:0] shift=0, parallel=0;
    integer bits=0, loads=0;
    always @(posedge pins[6]) begin
        shift={shift[14:0],pins[4]};
        bits=bits+1;
    end
    always @(posedge pins[7]) begin
        if(bits!=16 || pins[6] || shift[15:14]!=0) $fatal(1,"bad latch");
        if(shift[13:10]!=15) $display("BUS %0d",shift);
        parallel<=shift;
        bits=0; loads=loads+1;
    end

    // Idealized MC100EP195 model. The 2.2 ns common offset is illustrative.
    genvar n;
    generate for(n=0;n<4;n=n+1) begin: paths
        reg [9:0] code;
        always @(parallel) if(!parallel[10+n]) code<=parallel[9:0];
        always @(posedge pins[n]) begin
            if (loads!=12 || parallel[13:10]!==15 || ^code===1'bx)
                $fatal(1,"unconfigured");
            $display("IN %0d %0d %0d",n,code,$time);
            #(2200 + 10*code);
            $display("EDGE %0d %0d",n,$time);
        end
    end endgenerate

    integer fd, size, v, ident, i, limit;
    initial begin
        tick; rst_n=1;
        fd=$fopen("fine.txt","r");
        if(!fd) $fatal(1,"missing vectors");
        while($fscanf(fd,"%d",ident)==1) begin
            $display("CASE %0d",ident); loads=0;
            for(i=0;i<13;i=i+1) begin
                if($fscanf(fd,"%d",size)!=1) $fatal(1,"missing stream");
                repeat(size) begin
                    if($fscanf(fd,"%h",v)!=1) $fatal(1,"missing byte");
                    cmd=v; tick;
                end
                if(status[1:0] !== (i==12?1:2)) $fatal(1,"start");
                limit=0;
                while(status[1:0]!=0 && limit<4200) begin tick; limit=limit+1; end
                if(limit>=4200 || oe!==0) $fatal(1,"stop");
                cmd=79; tick; cmd=0; tick;
            end
        end
        $finish;
    end
endmodule
