`timescale 1ns/1ps
module sync_fifo #(parameter DATA_W = 8, parameter DEPTH = 4) (
    input  wire clk,
    input  wire rst_n,
    input  wire wr_en,
    input  wire rd_en,
    input  wire [DATA_W-1:0] din,
    output reg  [DATA_W-1:0] dout,
    output wire full,
    output wire empty,
    output reg  [2:0] count
);
    reg [DATA_W-1:0] mem [0:DEPTH-1];
    reg [1:0] wptr, rptr;
    assign full  = (count == DEPTH);
    assign empty = (count == 0);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= 2'd0; rptr <= 2'd0; count <= 3'd0; dout <= {DATA_W{1'b0}};
        end else begin
            if (wr_en && (!full || rd_en)) begin
                mem[wptr] <= din;
                wptr <= wptr + 1'b1;
            end
            if (rd_en && !empty) begin
                dout <= mem[rptr];
                rptr <= rptr + 1'b1;
            end
            if ((wr_en && !full) && !(rd_en && !empty))
                count <= count + 1'b1;
            else if ((rd_en && !empty) && !(wr_en && (!full || rd_en)))
                count <= count - 1'b1;
        end
    end
endmodule
