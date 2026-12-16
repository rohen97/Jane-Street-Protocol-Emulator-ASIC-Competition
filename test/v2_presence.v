`timescale 1ns/1ps
module v2_presence;
    reg clk=0, rst_n=0, low=0;
    reg [7:0] cmd=0;
    wire [7:0] status, data, oe;
    wire [7:0] pins={7'b0, !(oe[0] || low)};
    tt_um_rohen_engine chip(.clk(clk),.rst_n(rst_n),.ena(1'b1),.ui_in(cmd),
        .uo_out(status),.uio_in(pins),.uio_out(data),.uio_oe(oe));
    integer fd, value, mode, t;
    task tick;
        begin
            #100 clk=1; #100 clk=0;
            if (rst_n && ((data & oe)!==0 || oe[7:1]!==0)) $fatal(1,"not open drain");
        end
    endtask
    task read_byte(input [7:0] selector, input [7:0] expected);
        begin
            cmd=selector; tick;
            if(status!==expected) $fatal(1,"case %d got %h expected %h",mode,status,expected);
        end
    endtask
    initial begin
        for(mode=0; mode<3; mode=mode+1) begin
            rst_n=0; low=0; tick; rst_n=1;
            fd=$fopen("presence.hex","r");
            if(!fd) $fatal(1,"missing image");
            while($fscanf(fd,"%h",value)==1) begin cmd=value; tick; end
            $fclose(fd);
            for(t=0;t<4820;t=t+1) begin
                // Released at 2400. Device responds 30 us later for 120 us.
                low=(mode==2 || (mode==1 && t>=2550 && t<3150));
                tick;
                if(oe[0] !== (t<2400)) $fatal(1,"reset width");
            end
            cmd=128; tick;
            read_byte(192,mode==0);
            read_byte(194,17);
            read_byte(197,mode==2 ? 66 : 2);
            cmd=129; tick;
            read_byte(194,mode==2 ? 254 : 18);
        end
        $display("PASS presence, absence and stuck low");
        $finish;
    end
endmodule
