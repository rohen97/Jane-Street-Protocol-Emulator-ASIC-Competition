`timescale 1ps/1ps
// Observe public pins and event bytes only. No internal signal shortcuts.
module v5_pulse;
    reg clk=0, rst_n=0, ena=1;
    reg [7:0] cmd=0, pads=17, image[0:511];
    wire [7:0] status, data, oe;
    tt_um_rohen_engine dut(.clk(clk), .ena(ena), .rst_n(rst_n), .ui_in(cmd),
        .uo_out(status), .uio_in(pads), .uio_out(data), .uio_oe(oe));
    always #10000 clk=~clk;
    integer fd, size, j, k, bank, count, phase, width, trials=0, mode;
    reg [7:0] selects, lock=0, held=0, expected;
    // Monitor direction on every transition, including between clocks.
    always @(oe or lock or held or data) begin
        if ((oe & lock) !== 0) $fatal(1,"early drive %0t trial %0d",$time,trials);
        if ((oe & held) !== held || (data & held) !== (8'h08 & held))
            $fatal(1,"neighbour disturbed at %0t",$time);
    end
    task send(input [7:0] x);
        begin
            @(negedge clk); cmd=x;
            @(posedge clk); #10;
        end
    endtask
    task load;
        begin
            lock=0; held=0; rst_n=0; pads=17; ena=1; send(0);
            rst_n=1;
            for(j=0;j<size;j=j+1) send(image[j]);
            repeat(5) @(negedge clk);
            pads=0;
            repeat(8) @(negedge clk);
            if(oe!==8'h88 || (data & oe)!==8'h08) $fatal(1,"initial drive");
        end
    endtask
    task interrupt_or_finish(input integer normal);
        begin
            if(normal) repeat(20) @(negedge clk);
            #(phase);
            if(oe!==8'h88 || (data & oe)!==8'h08) $fatal(1,"missing drive before cut");
            pads=selects;
            #1;
            lock=selects<<3;
            #(width-1); pads=0;
            // A new select must first reach the program, then MARK and DRIVE.
            #79000; lock=0;
            repeat(5) @(negedge clk);
            if(oe!==8'h88 || (data & oe)!==8'h08) $fatal(1,"failed restart");
        end
    endtask
    initial begin
        fd=$fopen("pulse.txt","r");
        if(!fd || $fscanf(fd,"%d",size)!=1 || size>512) $fatal(1,"image");
        for(j=0;j<size;j=j+1)
            if($fscanf(fd,"%h",image[j])!=1) $fatal(1,"byte");
        while($fscanf(fd,"%d%d%d",selects,phase,width)==3) begin
            load;
            held=8'h88 & ~(selects<<3);
            repeat(3) interrupt_or_finish(0);
            interrupt_or_finish(1);
            repeat(20) @(negedge clk);
            held=0; pads=17; #1; lock=8'h88;
            repeat(12) send(0);
            if(status[1:0]!==3) $fatal(1,"unexpected stop");
            send(75);
            for(bank=0;bank<2;bank=bank+1) begin
                count=selects[4*bank] ? 10 : 2;
                send(128+32*bank); send(197);
                if(status!==count[7:0]) $fatal(1,"flags %h count %d",status,count);
                for(k=0;k<count;k=k+1) begin
                    send(128+32*bank+k); send(194);
                    expected=!k[0] ? 8'h10 : (count==10 && k<6 ? 8'hfd : 8'h11);
                    if(status!==expected) $fatal(1,"event %d got %h want %h",k,status,expected);
                end
            end
            trials=trials+1;
        end
        for(mode=0;mode<3;mode=mode+1) begin
            load;
            #1000 pads=17; #1 lock=8'h88;
            #1999 pads=0;
            case(mode)
                0: cmd=75;
                1: rst_n=0;
                2: ena=0;
            endcase
            @(negedge clk); cmd=0; rst_n=1; ena=1;
            repeat(20) @(negedge clk);
            if(oe!==0) $fatal(1,"stale output after cancellation");
        end
        $display("PASS %0d streams",trials);
        $finish;
    end
endmodule
