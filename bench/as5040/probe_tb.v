`timescale 1ns/1ps
module probe_tb;
  reg clk = 0, rst_n = 0, loading = 1, armed = 0, active_do = 0;
  reg [7:0] cmd = 0, byte_in = 0;
  wire [7:0] status;
  tri0 sensor_do;
  assign sensor_do = active_do && !status[0] ? 1'b1 : 1'bz;
  wire [7:0] bus_in = loading ? byte_in : {7'b0, sensor_do};
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(cmd), .uio_in(bus_in), .uo_out(status));
  always #20 clk = !clk;

  reg [7:0] program_bytes [0:2];
  integer retry_mode = 0, timeout_count = 0;
  reg [7:0] retry_image[0:3];
  string retry_file;
  integer external_image;
  integer requests = 0, reply_on = 1;
  always @(negedge status[0]) if (armed) requests = requests + 1;
  integer arrival, i, ready_ns = -1, release_ns = -1, matched = -1;
  reg [7:0] stamp;
  reg [3:0] terminal_status;
  reg reading = 0;
  always @(status[0]) begin
    if (reading) $fatal(1, "chip select changed during timestamp readback");
  end
  time selected_at;
  initial begin
    wait (armed);
    repeat (reply_on) @(negedge status[0]);
    if (arrival >= 0) begin
      #(arrival);
      active_do = 1;
    end
  end

  initial begin
    if (!$value$plusargs("REPLY_NS=%d", arrival)) $fatal(1, "missing REPLY_NS");
    if ($value$plusargs("REPLY_ON=%d", reply_on) && reply_on < 1) $fatal;
    $readmemh("probe.hex", program_bytes);
    retry_mode = $test$plusargs("RETRY");
    external_image = $value$plusargs("RETRY_HEX=%s",retry_file);
    if (external_image) $readmemh(retry_file,retry_image);
    repeat (14) @(negedge clk);  // idle CSn high for more than 500 ns
    rst_n = 1;
    for (i = 0; i < 3+retry_mode; i = i+1) begin
      cmd = 16+i; if (retry_mode && external_image) byte_in = retry_image[i];
      else if (retry_mode && i == 0) byte_in = 8'h4e;
      else byte_in = program_bytes[i-retry_mode]; @(negedge clk);
    end
    loading = 0; armed = 1; cmd = retry_mode ? 48 : 32; @(negedge clk); cmd = 0;
    @(negedge status[0]); selected_at = $time;
    repeat (reply_on == 1 ? 12 : 100) begin
      @(posedge clk); #1;
      if ((^status) === 1'bx) $fatal(1, "unknown status");
      if (retry_mode && status[0] && $time-selected_at-1 == (requests-1)*840+200 && requests < reply_on) begin
        if (status[3:0] !== 4'b0111) $fatal(1, "expected running timeout");
        timeout_count = timeout_count + 1;
      end
      if (retry_mode && requests == reply_on && status[3] && matched != 1) begin
        matched = 1;
        ready_ns = $time-selected_at-1;
      end
      if (ready_ns < 0 && (status[3] || status[2])) begin
        if (status[3] == status[2]) $fatal(1, "ambiguous verdict");
        ready_ns = $time-selected_at-1;
        matched = status[3];
      end
      if (release_ns < 0 && status[0]) release_ns = $time-selected_at-1;
    end
    if (retry_mode && (timeout_count != reply_on-1 || status[3:0] !== 9 || requests != reply_on)) $fatal(1, "retry sequence failed");
    if (ready_ns < 0 || status[1]) $fatal(1, "no terminal result");
    terminal_status = status[3:0];
    reading = 1;
    cmd = 128; #1;
    stamp[3:0] = status[7:4];
    if (status[3:0] !== terminal_status) $fatal(1, "low-nibble read changed status");
    cmd = 129; @(posedge clk); #1;
    stamp[7:4] = status[7:4];
    if (status[3:0] !== terminal_status) $fatal(1, "high-nibble read changed status");
    cmd = 0; #1;
    if (status !== {4'b0, terminal_status}) $fatal(1, "return to status failed");
    if ((^stamp) === 1'bx) $fatal(1, "unknown timestamp");
    $display("REQUESTS %0d", requests);
    $display("OBS %0d %0d %0d %0d", matched, stamp, ready_ns, release_ns);
    $finish;
  end
  initial begin #6000; $fatal(1, "probe stalled"); end
endmodule
