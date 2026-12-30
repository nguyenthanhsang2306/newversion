`timescale 1ns/1ps
module counter #(parameter WIDTH = 4) (
    input  wire clk,
    input  wire rst_n,
    input  wire en,
    input  wire up_down,
    output reg [WIDTH-1:0] count
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            count <= {WIDTH{1'b0}};
        else if (en)
            count <= up_down ? (count + 1'b1) : (count - 1'b1);
    end
endmodule
