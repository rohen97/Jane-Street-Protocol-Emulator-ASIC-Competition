`timescale 1ns/1ps
// Observe the interface through the project pins. All times are relative to
// the first falling edge of CSn, including the edges on subsequent retries.
module probe_tb;
  localparam integer PERIOD_NS = 40;
  localparam integer MIN_HIGH_NS = 500;
  reg clk = 0, rst_n = 0, loading = 1, armed = 0, active_do = 0;
  reg [7:0] cmd = 0, byte_in = 0;
  wire [7:0] status;
  wire cs_n = status[0];
  tri0 sensor_do;
  assign sensor_do = active_do && !cs_n ? 1'b1 : 1'bz;
  wire [7:0] bus_in = loading ? byte_in : {7'b0, sensor_do};
  tt_um_rohen_engine dut(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(cmd), .uio_in(bus_in), .uo_out(status));
  always #(PERIOD_NS/2) clk = !clk;

  reg [7:0] probe [0:2], retry_image [0:3];
  string retry_file;
  integer arrival, i, reply_on = 1, requests = 0, timeout_count = 0;
  integer ready_ns = -1, release_ns = -1, matched = -1;
  reg [7:0] stamp;
  reg [3:0] terminal_status;
  reg reading = 0, retry_mode = 0;
  time started_at, selected_at, last_release;

  // Record physical pin transitions independently of the programmed duration.
  always @(cs_n) if (armed) begin
    if (reading) $fatal(1, "chip select changed during timestamp readback");
    if (cs_n === 1'b0) begin
      if (requests == 0)
        selected_at = $time;
      else if ($time - last_release < MIN_HIGH_NS)
        $fatal(1, "CSn high for less than 500 ns");
      requests = requests + 1;
    end else if (cs_n === 1'b1) begin
      last_release = $time;
      if (release_ns < 0) release_ns = $time - selected_at;
    end else begin
      $fatal(1, "unknown CSn");
    end
    if (retry_mode) $display("EDGE %0d %0d", $time - selected_at, cs_n);
  end

  // The peer acts on a real select edge. A negative arrival means silence.
  initial begin
    wait (armed);
    repeat (reply_on) @(negedge cs_n);
    if (arrival >= 0) begin
      #(arrival);
      active_do = 1;
    end
  end

  initial begin
    if (!$value$plusargs("REPLY_NS=%d", arrival)) $fatal(1, "missing REPLY_NS");
    if ($value$plusargs("REPLY_ON=%d", reply_on) && (reply_on < 1 || reply_on > 64))
      $fatal(1, "REPLY_ON must be 1 through 64");
    $readmemh("probe.hex", probe);
    retry_mode = $test$plusargs("RETRY");
    if ($value$plusargs("RETRY_HEX=%s", retry_file)) begin
      $readmemh(retry_file, retry_image);
    end else begin
      retry_image[0] = 8'h4e;  // HIGH 15, the original 840 ns benchmark
      for (i = 0; i < 3; i = i+1) retry_image[i+1] = probe[i];
    end

    repeat (14) @(negedge clk);
    rst_n = 1;
    for (i = 0; i < (retry_mode ? 4 : 3); i = i+1) begin
      cmd = 8'h10 + i;
      byte_in = retry_mode ? retry_image[i] : probe[i];
      @(negedge clk);
    end
    loading = 0;
    cmd = 0;
    repeat (2) @(negedge clk);  // Clear loader bits from the synchronizer.
    armed = 1;
    cmd = retry_mode ? 8'h30 : 8'h20;
    @(posedge clk);
    started_at = $time;
    @(negedge clk);
    cmd = 0;
    @(negedge cs_n);
    // Allow the longest supported 21-clock program plus time to check idle.
    repeat (21 * (reply_on - 1) + 12) begin
      @(posedge clk); #1;
      if ((^status) === 1'bx) $fatal(1, "unknown status");
      if (status[3] && status[2]) $fatal(1, "ambiguous verdict");
      if (retry_mode && cs_n && last_release == $time - 1 && requests < reply_on) begin
        if (status[3:0] !== 4'b0111) $fatal(1, "expected running timeout");
        timeout_count = timeout_count + 1;
      end
      if (ready_ns < 0 && (status[3] || (!retry_mode && status[2]))) begin
        ready_ns = $time - selected_at - 1;
        matched = status[3];
      end
    end
    if (retry_mode && (timeout_count != reply_on - 1 || status[3:0] !== 9 || requests != reply_on))
      $fatal(1, "retry sequence failed");
    if (ready_ns < 0 || status[1]) $fatal(1, "no terminal result");

    terminal_status = status[3:0];
    $display("HOST %0d %0d", terminal_status, ($time - started_at) / PERIOD_NS);
    reading = 1;
    cmd = 8'h80; #1;
    stamp[3:0] = status[7:4];
    if (status[3:0] !== terminal_status) $fatal(1, "low-nibble read changed status");
    cmd = 8'h81; @(posedge clk); #1;
    stamp[7:4] = status[7:4];
    if (status[3:0] !== terminal_status) $fatal(1, "high-nibble read changed status");
    cmd = 0; #1;
    if (status !== {4'b0, terminal_status}) $fatal(1, "return to status failed");
    if ((^stamp) === 1'bx) $fatal(1, "unknown timestamp");
    $display("REQUESTS %0d", requests);
    $display("OBS %0d %0d %0d %0d", matched, stamp, ready_ns, release_ns);
    $finish;
  end
  initial begin #65000; $fatal(1, "probe stalled"); end
endmodule
