`timescale 1ns/1ps
module signed_alu (
    input  wire signed [7:0] a,
    input  wire signed [7:0] b,
    input  wire [1:0] op, // 0=ADD, 1=SUB, 2=XOR, 3=SAT_ADD
    output reg signed [7:0] y,
    output reg overflow
);
    reg signed [8:0] sum9, diff9;
    always @(*) begin
        y = 8'sd0;
        overflow = 1'b0;
        sum9 = {a[7], a} + {b[7], b};
        diff9 = {a[7], a} - {b[7], b};
        case (op)
            2'd0: begin
                y = sum9[7:0];
                overflow = (sum9[8] ^ sum9[7]);
            end
            2'd1: begin
                y = diff9[7:0];
                overflow = (diff9[8] ^ diff9[7]);
            end
            2'd2: begin
                y = a ^ b;
                overflow = 1'b0;
            end
            2'd3: begin
                overflow = (sum9[8] ^ sum9[7]);
                if (overflow)
                    y = sum9[8] ? -8'sd128 : 8'sd127;
                else
                    y = sum9[7:0];
            end
        endcase
    end
endmodule
