`timescale 1ns/1ps
module sync_fifo #(
    parameter DATA_W = 8,
    parameter DEPTH = 4,
    parameter PTR_W = $clog2(DEPTH),
    parameter CNT_W = $clog2(DEPTH + 1)
) (
    input  wire clk,
    input  wire rst_n,
    input  wire wr_en,
    input  wire rd_en,
    input  wire [DATA_W-1:0] din,
    output reg  [DATA_W-1:0] dout,
    output wire full,
    output wire empty,
    output reg  [CNT_W-1:0] count
);
    reg [DATA_W-1:0] mem [0:DEPTH-1];
    reg [PTR_W-1:0] wptr, rptr;
    assign full  = (count == DEPTH);
    assign empty = (count == 0);
    wire do_rd = rd_en && !empty;
    wire do_wr = wr_en && (!full || do_rd);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= {PTR_W{1'b0}}; rptr <= {PTR_W{1'b0}};
            count <= {CNT_W{1'b0}}; dout <= {DATA_W{1'b0}};
        end else begin
            if (do_wr) begin
                mem[wptr] <= din;
                wptr <= (wptr == DEPTH - 1) ? {PTR_W{1'b0}} : (wptr + 1'b1);
            end
            if (do_rd) begin
                dout <= mem[rptr];
                rptr <= (rptr == DEPTH - 1) ? {PTR_W{1'b0}} : (rptr + 1'b1);
            end
            if (do_wr && !do_rd)
                count <= count + 1'b1;
            else if (do_rd && !do_wr)
                count <= count - 1'b1;
        end
    end
endmodule
