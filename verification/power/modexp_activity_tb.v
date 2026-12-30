// Stimulus for the activity capture of the as-built `modexp` netlist.
// flow/run_power.py compiles this with the PDK's cell models and runs it.
//
// Inputs change on the falling edge, so no input moves at a sampling edge.
// The VCD holds the nets of `dut` for the capture window only:
//
//   +idle=N     N clock cycles after reset with `start` low
//   +vectors=F  one `base exp mod` (hex) line per exponentiation. The first is
//               a warm-up before the window; the rest run back to back, each
//               `start` driven in the cycle that shows the previous `done`.
//
// `+out=F` gets one `result cycles` line per exponentiation in the window (idle:
// one `result done_count` line). `+vcd=F` names the waveform.

`timescale 1ns/1ps

module activity_tb;
  parameter integer PERIOD_NS = 40;

  reg         clk = 1'b0;
  reg         rst_n = 1'b0;
  reg         start = 1'b0;
  reg  [15:0] base_in = 16'd0, exp_in = 16'd0, mod_in = 16'd0;
  wire        done;
  wire [15:0] result;

  modexp dut (
      .clk(clk), .rst_n(rst_n), .start(start), .base_in(base_in),
      .exp_in(exp_in), .mod_in(mod_in), .done(done), .result(result));

  always #(PERIOD_NS / 2) clk = ~clk;

  reg [8*512-1:0] vectors_path, out_path, vcd_path;
  integer vectors, out, idle, cycles, dones, got;
  reg [15:0] b, e, m;

  // Entered and left on a falling edge.
  task run_one(output integer taken);
    begin
      base_in = b;
      exp_in = e;
      mod_in = m;
      start = 1'b1;
      @(negedge clk);
      start = 1'b0;
      taken = 1;
      while (done !== 1'b1) begin
        @(negedge clk);
        taken = taken + 1;
        if (taken > 20000) begin
          $display("FATAL: no done");
          $finish;
        end
      end
    end
  endtask

  initial begin
    if (!$value$plusargs("out=%s", out_path) || !$value$plusargs("vcd=%s", vcd_path)) begin
      $display("FATAL: +out and +vcd are required");
      $finish;
    end
    out = $fopen(out_path, "w");
    repeat (3) @(negedge clk);
    rst_n = 1'b1;
    repeat (2) @(negedge clk);

    if ($value$plusargs("idle=%d", idle)) begin
      dones = 0;
      $dumpfile(vcd_path);
      $dumpvars(0, dut);
      repeat (idle) begin
        @(negedge clk);
        if (done !== 1'b0) dones = dones + 1;
      end
      $fwrite(out, "%0d %0d\n", result, dones);
    end else begin
      if (!$value$plusargs("vectors=%s", vectors_path)) begin
        $display("FATAL: +idle or +vectors is required");
        $finish;
      end
      vectors = $fopen(vectors_path, "r");
      got = $fscanf(vectors, "%h %h %h\n", b, e, m);
      run_one(cycles);
      $dumpfile(vcd_path);
      $dumpvars(0, dut);
      while ($fscanf(vectors, "%h %h %h\n", b, e, m) == 3) begin
        run_one(cycles);
        $fwrite(out, "%0d %0d\n", result, cycles);
      end
      $fclose(vectors);
    end
    $fclose(out);
    $finish;
  end
endmodule
