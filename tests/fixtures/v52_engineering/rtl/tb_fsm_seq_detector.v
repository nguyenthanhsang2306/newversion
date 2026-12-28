`timescale 1ns/1ps
module tb_fsm_seq_detector;
    reg clk = 0, rst_n = 0, din = 0;
    wire detected;
    reg [10:0] seq     = 11'b1011011_0000;
    // Cycle-accurate expected Moore output for overlapping "1011" on index 10..0:
    // Bit idx 7 transitions S3->S1 with detected=1; idx 4 transitions S3->S1 with detected=1.
    reg [10:0] exp_det = 11'b0001001_0000;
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
            if (detected !== exp_det[i]) errs = errs + 1;
            if (detected) hits = hits + 1;
            @(posedge clk);
        end
        if (hits !== 2 || errs !== 0)
            $display("TEST_FAIL:fsm_seq_detector:hits=%0d,errs=%0d", hits, errs);
        else
            $display("TEST_PASS:fsm_seq_detector:%0d", hits);
        $finish;
    end
endmodule
