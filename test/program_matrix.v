`timescale 1ns/1ps
// All writes, stimulation and observations use only the project pins.
module program_matrix;
  reg clk = 0, rst_n = 0;
  reg [7:0] cmd = 0, data = 0;
  wire [7:0] status;
  integer half_period = 20;
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(cmd), .uio_in(data), .uo_out(status));

  task tick;
    begin
      #(half_period) clk = 1;
      #(half_period) clk = 0;
    end
  endtask

  task start_program(input [7:0] mode);
    begin
      // Drain any loader bits from the two input registers.
      data = 0;
      cmd = 0;
      repeat (2) tick;
      cmd = mode;
      tick;
      cmd = 0;
    end
  endtask

  task check_frame(input integer kind, input [7:0] value);
    reg [7:0] pid;
    reg [33:0] frame;
    integer bit_index, first_bit, end_bit;
    begin
      pid = {~^(value & 8'h3a), ^(value & 8'h17), value[5:0]};
      frame = kind == 0 ? {24'b0,1'b1,value,1'b0}
                        : {1'b1,pid,1'b0, 1'b1,8'h55,1'b0, 1'b1,13'b0};
      first_bit = (kind == 4) ? 24 : 0;
      end_bit = (kind == 0) ? 10 : (kind == 3) ? 24 : 34;
      start_program(8'h20);
      for (bit_index = first_bit; bit_index < end_bit; bit_index = bit_index+1)
        repeat (4) begin
          tick;
          if (status[0] !== frame[bit_index])
            $fatal(1, "frame type=%d value=%d bit=%d", kind, value, bit_index);
        end
      if (status !== 1) $fatal(1, "frame did not finish idle");
    end
  endtask

  task read_stamp(output reg [7:0] stamp);
    begin
      cmd = 128; #1; stamp[3:0] = status[7:4];
      cmd = 129; #1; stamp[7:4] = status[7:4];
      cmd = 0; #1;
      if (status !== 9 || ^stamp === 1'bx) $fatal(1, "unstable read");
    end
  endtask

  task check_attempt(input integer target, input integer sample, input integer limit);
    integer attempt, phase, halt_edge;
    reg [7:0] stamp, later_stamp;
    time start_time;
    begin
      rst_n = 0;
      tick;
      rst_n = 1;
      start_program(8'h30);
      start_time = $time;
      // target=0 keeps the peer silent. Assert the raw input two clocks
      // before the chosen decision sample. Check each select and release.
      for (attempt = 1; attempt <= (target == 0 ? 64 : target); attempt = attempt+1) begin
        repeat (19 - limit) begin
          tick;
          if (status[1:0] !== 3) $fatal(1, "guard interval");
        end
        tick;
        if (status[1:0] !== 2) $fatal(1, "missing request");
        for (phase = 1; phase <= (attempt == target ? sample : limit); phase = phase+1) begin
          data = (attempt == target && phase >= sample-2);
          tick;
          if (attempt == target && phase == sample) begin
            if (status !== 10) $fatal(1, "missing match");
          end else if (phase == limit) begin
            if (status !== 7) $fatal(1, "timeout failed to release");
          end else if (status[3] !== 0 || status[1:0] !== 2)
            $fatal(1, "early match or release");
        end
      end
      data = 0;
      tick;
      if (target == 0) begin
        if (status !== 7) $fatal(1, "silence did not leave retry running");
        $display("SILENT %0d %0d",limit,status);
      end else begin
        if (status !== 9) $fatal(1, "expected successful halt");
        // Count actual execution edges, then read immediately after HALT.
        halt_edge = ($time - start_time) / (2 * half_period);
        read_stamp(stamp);
        if (target <= 64)
          repeat (1281 - halt_edge) tick;
        read_stamp(later_stamp);
        if (stamp !== later_stamp) $fatal(1, "timestamp changed after halt");
        $display("MATCH %0d %0d %0d %0d %0d %0d",limit,target,sample,stamp,status,halt_edge);
      end
    end
  endtask

  // Measure from the observed falling edge. Never stimulate on a clock edge.
  task check_boundary(input integer limit, input integer delay_ns);
    reg [7:0] stamp;
    begin
      rst_n = 0;
      tick;
      rst_n = 1;
      start_program(8'h30);
      fork
        begin
          @(negedge status[0]);
          #(delay_ns) data = 1;
          @(posedge status[0]);
          data = 0;
        end
        begin
          repeat (22) tick;
          if (status === 9) read_stamp(stamp);
          else if (status === 7) stamp = 0;
          else $fatal(1, "unexpected boundary verdict");
          $display("BOUNDARY %0d %0d %0d %0d",limit,delay_ns,status,stamp);
        end
      join
    end
  endtask

  integer images, kind, value, size, address, count, decision, sync_id, limit;
  time header_start;
  initial begin
    tick;
    rst_n = 1;
    images = $fopen("images.txt", "r");
    if (!images) $fatal(1, "missing program images");
    while ($fscanf(images, "%d %d %d", kind, value, size) == 3) begin
      half_period = (kind == 0 || kind == 2 || kind == 5) ? 20 : 12500;
      for (address = 0; address < size; address = address+1) begin
        if ($fscanf(images, "%h", data) != 1) $fatal(1, "short image");
        cmd = 16 + address;
        tick;
        if (kind == 4 && status !== 1) $fatal(1, "select changed during reload");
      end
      cmd = 0;
      if (kind == 2 || kind == 5) begin
        limit = kind == 2 ? 5 : 6;
        check_boundary(limit,119);
        check_boundary(limit,121);
        check_boundary(limit,159);
        check_boundary(limit,161);
        for (count = 1; count <= 65; count = count+1)
          for (decision = 3; decision <= limit; decision = decision+1)
            check_attempt(count,decision,limit);
        check_attempt(0,0,limit);
        // A silent run keeps retrying. Stop before writing the next image.
        rst_n = 0;
        tick;
        rst_n = 1;
      end else begin
        if (kind == 3) begin
          sync_id = value;
          header_start = $time + 3 * 25000; // after two idle clocks and start
        end
        check_frame(kind,value);
        if (kind == 4 && (value != sync_id || $time-header_start > 4760000))
          $fatal(1, "split LIN header ID or duration");
        $display("FRAME %0d %0d",kind,value);
      end
    end
    $fclose(images);
    $finish;
  end
endmodule
