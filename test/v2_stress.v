`timescale 1ns/1ps
// A pin-only scoreboard driven by an independent Python schedule.
module v2_stress;
    reg clk=0, rst_n=0;
    reg [7:0] ui, pads, want_oe, want_result, want_data;
    wire [7:0] result, oe, data;
    tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
        .ui_in(ui), .uo_out(result), .uio_in(pads), .uio_oe(oe), .uio_out(data));

    integer file_id, row=0, fields, length;
    initial begin
        file_id=$fopen("stress.txt","r");
        if (!file_id || $fscanf(file_id,"%d",length)!=1) $fatal(1,"no vectors");
        ui=0; pads=0; #10 clk=1; #10 clk=0; rst_n=1;
        while (row<length) begin
            fields=$fscanf(file_id,"%h %h %h %h %h",ui,pads,want_oe,want_data,want_result);
            if (fields!=5) $fatal(1,"missing vector %d",row);
            #10 clk=1; #10 clk=0;
            if (oe!==want_oe || (data & oe)!==want_data || result!==want_result)
                $fatal(1,"row %d: OE/data/UO=%h/%h/%h expected %h/%h/%h",
                    row,oe,data & oe,result,want_oe,want_data,want_result);
            row=row+1;
        end
        $display("PASS %0d pin vectors",row);
        $finish;
    end
endmodule
