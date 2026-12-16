`timescale 1ns/1ps
// One external SPI controller, two chip programs. No internal probes.
module v2_reactive;
    reg clk=0, rst_n=0;
    reg [7:0] cmd=0, peer=1;
    wire [7:0] status, data, oe;
    wire [7:0] pins = (oe & data) | (~oe & peer);
    tt_um_rohen_engine chip(.clk(clk), .rst_n(rst_n), .ena(1'b1),
        .ui_in(cmd), .uo_out(status), .uio_in(pins), .uio_out(data), .uio_oe(oe));

    task tick;
        begin
            #10 clk=1; #10 clk=0;
            if (rst_n && (^oe === 1'bx || ^pins === 1'bx)) $fatal(1,"unknown pin");
        end
    endtask
    task send(input [7:0] value);
        begin cmd=value; tick; end
    endtask
    task word(input [23:0] bits);
        integer j;
        begin
            for (j=5; j>=0; j=j-1) begin
                send(8'h50 | ((bits >> (4*j)) & 15));
                if (oe !== 0) $fatal(1,"driving while loading");
            end
        end
    endtask
    task start;
        begin
            send(8'hc6);
            if (status !== 0) $fatal(1,"blocked program");
            send(8'h4a); cmd=0;
        end
    endtask
    task check_bank(input integer bank, input [7:0] flags);
        begin
            send(128 + 32*bank); send(8'hc5);
            if (status !== flags) $fatal(1,"bank %d flags %h expected %h",bank,status,flags);
        end
    endtask
    task record(input integer bank, input integer index, input [15:0] stamp,
                input [7:0] tag, input [15:0] payload);
        reg [39:0] actual;
        integer b;
        begin
            send(128 + 32*bank + index);
            for (b=0; b<5; b=b+1) begin
                send(192+b);
                actual[b*8+:8]=status;
            end
            if (actual !== {stamp,tag,payload})
                $fatal(1,"bank %d, record %d: %h expected %h",bank,index,actual,{stamp,tag,payload});
        end
    endtask

    // Bit 0 is select, 1 is clock, 2 is MOSI. MISO on 3 and the trigger on
    // 4 have pull-downs. Observe OE as well as data to distinguish a driven
    // zero from a released pin.
    task transaction(input [7:0] request);
        integer bitno, cycle, t, launch, pulse, high_clocks;
        reg [15:0] reply;
        begin
            reply=0; launch=-1; pulse=-1; high_clocks=0;
            peer=0;
            for (bitno=7; bitno>=0; bitno=bitno-1) begin
                peer[2]=request[bitno];
                for (cycle=0; cycle<50; cycle=cycle+1) begin
                    peer[1]=(cycle>=25);
                    tick;
                    if (cmd !== 0 || oe !== 0) $fatal(1,"activity during request");
                end
            end
            peer=0;
            // The next rising engine clock is t=0 relative to the final
            // falling command edge. Receive sixteen bits on rising SPI edges.
            for (t=0; t<800; t=t+1) begin
                cycle=t%50;
                peer[1]=(cycle>=25);
                if (cycle==25) reply={reply[14:0],pins[3]};
                tick;
                if (cmd !== 0 || (oe & 8'he7)!==0 || status[1:0] !== 3)
                    $fatal(1,"wrong direction or unexpected stop");
                if (oe[3] && launch<0) launch=t;
                if (!oe[3] && launch>=0) $fatal(1,"early MISO release");
                if (oe[4]) begin
                    if (pulse<0) pulse=t;
                    if (!pins[4] || t!=pulse+high_clocks) $fatal(1,"broken pulse");
                    high_clocks=high_clocks+1;
                end
            end
            peer=0; repeat (8) tick;
            peer=1; repeat (18) tick;
            if (oe !== 0) $fatal(1,"MISO not released");
            $display("EXCHANGE %02x %04x %0d %0d %0d",request,reply,launch,pulse,high_clocks);
        end
    endtask

    // A deadline samples a registered event. A newly produced token is
    // visible on the following clock. An old token can be consumed then replaced.
    task check_tokens;
        begin
            send(64); word(24'h100001); word(24'hc00000); word(0);
            send(65); word(24'hd00003); word(24'h900055); word(24'hd00001);
            start; repeat (8) tick;
            check_bank(1,8'h42); record(1,0,4,8'h55,0); record(1,1,6,8'hfe,0);
            send(65); word(24'hd00002);
            start; repeat (5) tick;
            check_bank(1,8'h41); record(1,0,2,8'hfe,0);

            // Two events sent before the first wait coalesce.
            send(64); word(24'hc00000); word(24'hc00000); word(0);
            send(65); word(24'h100001); word(24'hd00000); word(24'hd00000);
            start; repeat (5) tick;
            check_bank(1,8'h41); record(1,0,3,8'hfe,0);
            // Consuming on the same edge as the second event retains it.
            send(65); word(24'hd00001); word(24'hd00000); word(24'h900066); word(0);
            start; repeat (6) tick;
            check_bank(1,1); record(1,0,3,8'h66,0);
            // A signal cannot satisfy its own sender's wait.
            send(64); word(24'hc00000); word(24'hd00000);
            send(65); start; repeat (3) tick;
            check_bank(0,8'h41); record(0,0,1,8'hfe,0);
            // Abort and reset must not carry a pending signal into a new run.
            send(64); word(24'hc00000); word(0);
            send(65); word(24'h100001); word(24'hd00000);
            start; tick; send(8'h4b);
            send(64); start; repeat (4) tick;
            check_bank(1,8'h41); record(1,0,2,8'hfe,0);
            send(64); word(24'hc00000); word(0);
            start; tick; rst_n=0; tick; rst_n=1; send(8'h4e);
            send(65); word(24'hd00000);
            start; repeat (2) tick;
            check_bank(1,8'h41); record(1,0,0,8'hfe,0);
            // The trigger wait has a wider counter than a plain pin wait.
            send(65); word(24'hd01000);
            start; repeat (4096) tick;
            if (status[1]!==1) $fatal(1,"event wait shortened at rollover");
            tick;
            if (status[1]!==0) $fatal(1,"missing long event timeout");
            check_bank(1,8'h41); record(1,0,4096,8'hfe,0);
            $display("PASS events");
        end
    endtask

    // Load A5 through the input synchronizer, then observe which marker ran.
    task branch_case(input [3:0] mode, input [7:0] value, input take);
        integer n;
        begin
            send(64); word(24'h100001);
            repeat (8) word(24'ha00000);
            word({4'hb,mode,3'h0,value,5'd12});
            word(24'h900011); word(0);
            word(24'h900012); word(0);
            start;
            for (n=7;n>=0;n=n-1) begin
                peer=(8'ha5 >> n) & 1; tick;
            end
            repeat (5) tick;
            check_bank(0,1);
            record(0,0,11,take ? 8'h12 : 8'h11,16'ha5);
        end
    endtask
    task check_branches;
        begin
            send(65);
            branch_case(0,8'ha5,1); branch_case(0,8'h25,0);
            branch_case(1,8'h01,1); branch_case(1,8'h02,0);
            branch_case(2,8'ha4,1); branch_case(2,8'ha7,0);
            branch_case(3,8'h80,1); branch_case(3,8'h7f,0);
            branch_case(4,8'h00,1); branch_case(12,8'h00,0);
            branch_case(5,8'h01,1); branch_case(5,8'h03,0);
            branch_case(8,8'ha5,0); branch_case(8,8'h25,1);
            $display("PASS branches");
        end
    endtask

    // Explicit budgets are set inside the retry loop. Reloading a limit
    // must not reset the count of misses, even after the event log fills.
    task silence(input integer limit, input integer configured);
        integer n, period, entries;
        begin
            period=2+configured;
            entries=(limit>16)?16:limit;
            send(65); send(64);
            if (configured) word(24'he80000 | (limit-1));
            word(24'h110000); word(24'h322000);
            start;
            for (n=0; n<limit*period; n=n+1) begin
                tick;
                if (status[0] !== (n+1 < limit*period)) $fatal(1,"retry budget %d at %d",limit,n);
            end
            if (oe!==0) $fatal(1,"exhaustion did not release pins");
            check_bank(0,8'h40 | (limit>16?128:0) | entries);
            for (n=0; n<entries; n=n+1)
                record(0,n,(n+1)*period-1,n+1==limit?8'hfe:8'hff,0);
        end
    endtask
    task check_budgets;
        begin
            peer=0;
            silence(1,1); silence(4,1); silence(16,1); silence(17,1);
            silence(64,1); silence(64,0);
            // Give the very last allowed sample the only high value.
            send(64); word(24'he80003); word(24'h110000); word(24'h322002);
            word(24'h900041); word(0);
            start; repeat (17) tick;
            peer=2; tick; peer=0; repeat (4) tick;
            check_bank(0,4);
            record(0,0,4,8'hff,0); record(0,1,9,8'hff,0);
            record(0,2,14,8'hff,0); record(0,3,20,8'h41,0);
            $display("PASS budgets");
        end
    endtask

    task reject(input [1:0] blocked);
        begin
            send(8'hc6);
            if (status!=={6'b0,blocked}) $fatal(1,"loader flags %h",status);
            send(8'h4a);
            if (status[1:0]!==0 || oe!==0) $fatal(1,"started an invalid image");
        end
    endtask
    task check_loader;
        integer count;
        begin
            for(count=1;count<=5;count=count+1) begin
                send(64); word(24'h111003); repeat (count) send(80);
                reject(1);
                send(65); word(24'h111003); reject(1);
            end
            send(64);
            send(65); repeat (32) word(24'h111000);
            start; repeat (32) tick;
            if (oe!==8'h10) $fatal(1,"short 32-word image");
            tick;
            if (oe!==0) $fatal(1,"fell off program into active pins");
            send(65); repeat (33) word(24'h111000);
            reject(2);
            send(65); word(24'h111001); word(0);
            start; tick;
            if (oe!==8'h10) $fatal(1,"clean reload did not recover");
            repeat (2) tick;
            $display("PASS loader");
        end
    endtask

    task check_modes;
        begin
            peer=0;
            send(64); word(24'h11100f);
            send(65); word(24'h11100f);
            start; tick;
            if (oe!==8'h11 || (data & oe)!==8'h11) $fatal(1,"missing dual output");
            send(8'h4f);
            if (oe!==0 || status!==1) $fatal(1,"leave must release both lanes");

            // Run two LOW cycles followed by HALT on the legacy byte engine.
            peer=1; send(8'h10);
            peer=8'hc0; send(8'h11);
            peer=0; send(8'h20);
            repeat(2) begin
                send(8'h4e);
                if (oe!==0 || status!==2) $fatal(1,"mode switch during byte program");
            end
            send(8'h4e);
            if (status!==1) $fatal(1,"mode changed on HALT edge");
            send(8'h4e);
            if (status!==8'ha0) $fatal(1,"idle entry refused");
            start; tick;
            if (oe!==0 || status!==8'ha0) $fatal(1,"stale dual banks after re-entry");
            check_bank(0,0); check_bank(1,0);
            send(8'h4f); send(8'h20); send(0);
            if (status!==2) $fatal(1,"lost original byte program");
            repeat(2) tick;
            if (status!==1) $fatal(1,"byte replay did not halt");
            $display("PASS modes");
        end
    endtask

    integer file_id, bank_id, size, i;
    reg [23:0] instruction;
    initial begin
        tick; rst_n=1; send(8'h4e);
        file_id=$fopen("reactive.hex","r");
        if (!file_id) $fatal(1,"missing programs");
        for (bank_id=0;bank_id<2;bank_id=bank_id+1) begin
            send(64+bank_id);
            if ($fscanf(file_id,"%d",size)!=1 || size>32) $fatal(1,"invalid image size");
            for(i=0;i<size;i=i+1) begin
                if ($fscanf(file_id,"%h",instruction)!=1) $fatal(1,"missing word");
                word(instruction);
            end
        end
        $fclose(file_id);
        start; repeat (8) tick;
        transaction(8'h25); transaction(8'ha4); transaction(8'ha5);
        transaction(8'ha5); transaction(8'h25); transaction(8'he5); transaction(8'ha5);
        send(8'h4b);
        check_bank(0,7); check_bank(1,3);
        record(0,0,416,8'ha1,16'h0025);
        record(0,1,1642,8'ha1,16'h25a4);
        record(0,2,2868,8'ha1,16'ha4a5); record(1,0,2868,8'hb1,0);
        record(0,3,4094,8'ha1,16'ha5a5); record(1,1,4094,8'hb1,0);
        record(0,4,5320,8'ha1,16'ha525);
        record(0,5,6546,8'ha1,16'h25e5);
        record(0,6,7772,8'ha1,16'he5a5); record(1,2,7772,8'hb1,0);
        start; repeat (8) tick;
        repeat (4) transaction(8'h25);
        transaction(8'ha5); send(8'h4b);
        check_bank(0,5); check_bank(1,1);
        record(1,0,5320,8'hb1,0);
        check_tokens;
        check_branches;
        check_budgets;
        check_loader;
        check_modes;
        $finish;
    end
endmodule
