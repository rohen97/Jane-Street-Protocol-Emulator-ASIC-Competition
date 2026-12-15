`timescale 1ns/1ps
// A pin-only fixture with an ideal pull-up on each line. Each lane may
// only sink current. In paired cases the two groups share the same bus.
module v2_i2c;
    localparam PAIRED = 0, PEER_TARGET = 1, PEER_CONTROLLER = 2;
    reg clk=0, reset_n=0;
    reg [7:0] command=0;
    wire [7:0] status, out, oe;
    reg [1:0] sink=0;
    wire [1:0] bus = ~(oe[1:0] | oe[5:4] | sink); // SCL, SDA
    wire [7:0] pins = {2'b11,bus,2'b11,bus};
    tt_um_rohen_engine chip(.clk(clk),.rst_n(reset_n),.ena(1'b1),
        .ui_in(command),.uo_out(status),.uio_in(pins),.uio_out(out),.uio_oe(oe));

    integer file_id, id, kind, rate, nack, stretch, stretch_after, late_setup, a, b, cycle;
    integer low_ticks, high_ticks, i, bank, event_id;
    reg [7:0] addr_byte, payload, flags;
    reg [39:0] entry;
    reg observing=0;
    reg [7:0] previous;
    task tick;
        begin
            #10 clk=1;
            #10 clk=0;
            if (oe !== (oe & 8'h33) || (oe & out) !== 0 || ^pins === 1'bx)
                $fatal(1,"invalid open-drain drive or unknown pin");
            if (!observing && oe!==0) $fatal(1,"output enabled outside execution");
            if (observing) begin
                if ({bus,oe[1:0],oe[5:4],sink} !== previous)
                    $display("PIN %0d %0d %0d %0d %0d",cycle,bus,oe[1:0],oe[5:4],sink);
                previous={bus,oe[1:0],oe[5:4],sink};
                cycle=cycle+1;
                if (cycle>30000) $fatal(1,"unbounded transfer");
            end
        end
    endtask

    task send(input [7:0] value);
        begin command=value; tick; end
    endtask

    task load(input integer lane, input integer size);
        integer j, d;
        reg [23:0] word;
        begin
            send(8'h40+lane);
            for (j=0;j<size;j=j+1) begin
                if ($fscanf(file_id,"%h",word)!=1) $fatal(1,"short program");
                for (d=5;d>=0;d=d-1) send(80+((word>>(4*d))&15));
            end
        end
    endtask

    // Behavioral target reacts to observed edges alone. It decodes the
    // actual address and R/W bit. The normal data delay is 360 ns.
    // One selected bit can arrive just before stretched SCL goes high.
    task peer_target;
        integer edges, age, data_delay;
        reg [1:0] last;
        reg [7:0] observed;
        reg selected;
        begin
            last=3; edges=0; age=0; selected=0; observed=0;
            while (status[1:0] !== 0) begin
                tick;
                if (last==3 && bus==2) begin
                    edges=0;
                    observed=0;
                    selected=0;
                end
                if (!last[1] && bus[1]) begin
                    if (edges<8) observed={observed[6:0],bus[0]};
                    edges=edges+1;
                    if (edges==8) selected=observed[7:1]==addr_byte[7:1] && nack!=1;
                end
                if (last[1] && !bus[1]) age=0;
                last=bus;
                if (!bus[1]) begin
                    age=age+1;
                    data_delay = edges==stretch_after && late_setup ? stretch-late_setup : 18;
                    if (age==data_delay) begin
                        sink[0]=0;
                        if (selected && edges==8) sink[0]=nack!=1;
                        if (selected && edges>=9 && edges<17 && observed[0])
                            sink[0]=!payload[16-edges];
                        if (selected && edges==17 && !observed[0]) sink[0]=nack!=2;
                    end
                    if (edges==stretch_after && selected) sink[1]=age<stretch;
                end
            end
        end
    endtask

    // A separate controller bit-bangs a transfer without sharing either
    // sequencer's program. It waits for SCL release on every bit.
    task peer_bit(input integer value, output reg sampled);
        begin
            sink[1]=1;
            repeat(18) tick;
            sink[0]=!value;
            repeat(low_ticks-18) tick;
            sink[1]=0;
            while (!bus[1] && oe[1]) tick;
            repeat(high_ticks) tick;
            sampled=bus[0];
        end
    endtask

    task peer_controller;
        integer j;
        reg ack;
        begin
            repeat(low_ticks) tick;
            sink[0]=1;
            repeat(high_ticks) tick;
            for (j=7;j>=0;j=j-1) peer_bit(addr_byte[j],ack);
            peer_bit(1,ack);
            if (!ack) begin
                for (j=7;j>=0;j=j-1) peer_bit(addr_byte[0] || payload[j],ack);
                peer_bit(1,ack);
            end
            sink[1]=1;
            repeat(18) tick;
            sink[0]=1;
            repeat(low_ticks-18) tick;
            sink[1]=0;
            repeat(high_ticks) tick;
            sink[0]=0;
            repeat(low_ticks) tick;
        end
    endtask

    initial begin
        file_id=$fopen("i2c.txt","r");
        if (!file_id) $fatal(1,"missing I2C programs");
        tick; reset_n=1; send(8'h4e);
        while ($fscanf(file_id,"%d %d %d %h %h %d %d %d %d %d %d",
            id,kind,rate,addr_byte,payload,nack,stretch,stretch_after,late_setup,a,b)==11) begin
            $display("CASE %0d",id);
            low_ticks=rate==100 ? 250 : 70;
            high_ticks=rate==100 ? 250 : 55;
            load(0,a); load(1,b);
            send(8'hc6);
            if (status!==0) $fatal(1,"loader blocked");
            repeat(3) send(0);
            send(8'h4a);
            command=0; cycle=0; previous=8'hff; observing=1;
            case (kind)
                PAIRED: while (status[1:0] !== 0) tick;
                PEER_TARGET: peer_target;
                PEER_CONTROLLER: peer_controller;
                default: $fatal(1,"bad fixture mode");
            endcase
            if (status!==8'ha0 || oe!==0) $fatal(1,"engine failed to halt or release");
            $display("END %0d",cycle);
            observing=0;
            sink=0;
            for (bank=0;bank<2;bank=bank+1) begin
                send(128+32*bank); send(8'hc5); flags=status;
                $display("FLAGS %0d %0d",bank,flags);
                for (event_id=0; event_id<flags[5:0]; event_id=event_id+1) begin
                    send(128+32*bank+event_id);
                    send(8'hc0); entry[7:0]=status;
                    send(8'hc1); entry[15:8]=status;
                    send(8'hc2); entry[23:16]=status;
                    send(8'hc3); entry[31:24]=status;
                    send(8'hc4); entry[39:32]=status;
                    $display("LOG %0d %0d %0d %0d",bank,entry[39:24],entry[23:16],entry[15:0]);
                end
            end
        end
        $fclose(file_id);
        $finish;
    end
endmodule
