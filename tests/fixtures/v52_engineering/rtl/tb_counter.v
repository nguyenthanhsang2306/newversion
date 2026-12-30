`timescale 1ns/1ps
module tb_counter;
    reg clk = 0;
    reg rst_n = 0;
    reg en = 0;
    reg up_down = 1;
    wire [3:0] count;
    integer errs = 0;
    integer ref_c = 0;
    integer k;

    counter #(.WIDTH(4)) dut (.clk(clk), .rst_n(rst_n), .en(en), .up_down(up_down), .count(count));
    always #5 clk = ~clk;

    initial begin
        #12;
        if (count !== 4'd0) errs = errs + 1;
        rst_n = 1; en = 1; up_down = 1;
        for (k = 0; k < 18; k = k + 1) begin
            @(posedge clk); #1;
            ref_c = (ref_c + 1) & 4'hF;
            if (count !== ref_c[3:0]) errs = errs + 1;
        end
        up_down = 0;
        for (k = 0; k < 5; k = k + 1) begin
            @(posedge clk); #1;
            ref_c = (ref_c - 1) & 4'hF;
            if (count !== ref_c[3:0]) errs = errs + 1;
        end
        en = 0;
        @(posedge clk); #1;
        if (count !== ref_c[3:0]) errs = errs + 1;
        if (errs == 0)
            $display("TEST_PASS:counter:25");
        else
            $display("TEST_FAIL:counter:%0d", errs);
        $finish;
    end
endmodule
