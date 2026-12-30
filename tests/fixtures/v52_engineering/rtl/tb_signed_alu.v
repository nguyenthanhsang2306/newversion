`timescale 1ns/1ps
module tb_signed_alu;
    reg signed [7:0] a = 0, b = 0;
    reg [1:0] op = 0;
    wire signed [7:0] y;
    wire overflow;
    integer errs = 0;

    signed_alu dut (.a(a), .b(b), .op(op), .y(y), .overflow(overflow));

    initial begin
        // Normal ADD
        a = 8'sd50; b = 8'sd20; op = 2'd0; #5;
        if (y !== 8'sd70 || overflow !== 1'b0) errs = errs + 1;
        // Positive wrap ADD: 100 + 50 = 150 -> -106, ovf=1
        a = 8'sd100; b = 8'sd50; op = 2'd0; #5;
        if (y !== -8'sd106 || overflow !== 1'b1) errs = errs + 1;
        // Saturated ADD positive clamp
        op = 2'd3; #5;
        if (y !== 8'sd127 || overflow !== 1'b1) errs = errs + 1;
        // Saturated ADD negative clamp: -90 + (-80) = -170 -> -128
        a = -8'sd90; b = -8'sd80; op = 2'd3; #5;
        if (y !== -8'sd128 || overflow !== 1'b1) errs = errs + 1;
        // SUB overflow: -100 - 50
        a = -8'sd100; b = 8'sd50; op = 2'd1; #5;
        if (overflow !== 1'b1) errs = errs + 1;
        // XOR
        a = 8'sh55; b = 8'sh0F; op = 2'd2; #5;
        if (y !== 8'sh5A || overflow !== 1'b0) errs = errs + 1;

        if (errs == 0)
            $display("TEST_PASS:signed_alu:6");
        else
            $display("TEST_FAIL:signed_alu:%0d", errs);
        $finish;
    end
endmodule
