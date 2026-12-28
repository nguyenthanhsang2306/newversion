`timescale 1ns/1ps
module tb_fsm_seq_detector;
    reg clk = 0, rst_n = 0, din = 0;
    wire detected;
    reg [11:0] vec = 12'b1011_0110_0101;
    // Checking overlapping "1011": indices 11..0: 1 0 1 1 -> hit on index 8; then 0 1 1 0 0 1 0 1 -> 0 hits -> actually test 1011011!
    reg [10:0] seq = 11'b1011011_0000;
    integer i, hits = 0, errs = 0;

    fsm_seq_detector dut (.clk(clk), .rst_n(rst_n), .din(din), .detected(detected));
    always #5 clk = ~clk;

    initial begin
        #12;
        if (detected !== 1'b0) errs = errs + 1;
        rst_n = 1;
        for (i = 10; i >= 0; i = i - 1) begin
            din = seq[i];
            #1;
            if (detected) hits = hits + 1;
            @(posedge clk);
        end
        // For "10110110000": exact two overlapping matches ("1011" at step 3 and "1011" ending at step 6)
        if (hits !== 2) errs = errs + 1;
        if (errs == 0)
            $display("TEST_PASS:fsm_seq_detector:%0d", hits);
        else
            $display("TEST_FAIL:fsm_seq_detector:%0d", errs);
        $finish;
    end
endmodule
