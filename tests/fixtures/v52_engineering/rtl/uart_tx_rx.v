`timescale 1ns/1ps
module uart_tx_rx #(parameter CLKS_PER_BIT = 4) (
    input  wire clk,
    input  wire rst_n,
    input  wire tx_start,
    input  wire [7:0] tx_data,
    output reg  tx_line,
    output reg  tx_busy,
    output reg  rx_valid,
    output reg  [7:0] rx_data
);
    localparam IDLE = 2'd0, START = 2'd1, DATA = 2'd2, STOP = 2'd3;
    reg [1:0] state;
    reg [3:0] clk_cnt;
    reg [2:0] bit_idx;
    reg [7:0] shift_reg;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE; tx_line <= 1'b1; tx_busy <= 1'b0;
            rx_valid <= 1'b0; rx_data <= 8'h00;
            clk_cnt <= 4'd0; bit_idx <= 3'd0; shift_reg <= 8'h00;
        end else begin
            rx_valid <= 1'b0;
            case (state)
                IDLE: begin
                    tx_line <= 1'b1;
                    if (tx_start) begin
                        shift_reg <= tx_data;
                        tx_busy <= 1'b1;
                        clk_cnt <= 4'd0;
                        state <= START;
                    end else begin
                        tx_busy <= 1'b0;
                    end
                end
                START: begin
                    tx_line <= 1'b0;
                    if (clk_cnt == CLKS_PER_BIT - 1) begin
                        clk_cnt <= 4'd0;
                        bit_idx <= 3'd0;
                        state <= DATA;
                    end else clk_cnt <= clk_cnt + 1'b1;
                end
                DATA: begin
                    tx_line <= shift_reg[bit_idx];
                    if (clk_cnt == CLKS_PER_BIT - 1) begin
                        clk_cnt <= 4'd0;
                        if (bit_idx == 3'd7) state <= STOP;
                        else bit_idx <= bit_idx + 1'b1;
                    end else clk_cnt <= clk_cnt + 1'b1;
                end
                STOP: begin
                    tx_line <= 1'b1;
                    if (clk_cnt == CLKS_PER_BIT - 1) begin
                        rx_data <= shift_reg;
                        rx_valid <= 1'b1;
                        tx_busy <= 1'b0;
                        state <= IDLE;
                    end else clk_cnt <= clk_cnt + 1'b1;
                end
            endcase
        end
    end
endmodule
