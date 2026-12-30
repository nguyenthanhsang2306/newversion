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
    reg [1:0] tx_state, rx_state;
    reg [3:0] tx_cnt, rx_cnt;
    reg [2:0] tx_bit_idx, rx_bit_idx;
    reg [7:0] tx_shift, rx_shift;

    // Transmitter: drives tx_line from tx_shift LSB-first
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            tx_state <= IDLE; tx_line <= 1'b1; tx_busy <= 1'b0;
            tx_cnt <= 4'd0; tx_bit_idx <= 3'd0; tx_shift <= 8'h00;
        end else begin
            case (tx_state)
                IDLE: begin
                    tx_line <= 1'b1;
                    if (tx_start) begin
                        tx_shift <= tx_data;
                        tx_busy <= 1'b1;
                        tx_cnt <= 4'd0;
                        tx_state <= START;
                    end else begin
                        tx_busy <= 1'b0;
                    end
                end
                START: begin
                    tx_line <= 1'b0;
                    if (tx_cnt == CLKS_PER_BIT - 1) begin
                        tx_cnt <= 4'd0;
                        tx_bit_idx <= 3'd0;
                        tx_state <= DATA;
                    end else tx_cnt <= tx_cnt + 1'b1;
                end
                DATA: begin
                    tx_line <= tx_shift[tx_bit_idx];
                    if (tx_cnt == CLKS_PER_BIT - 1) begin
                        tx_cnt <= 4'd0;
                        if (tx_bit_idx == 3'd7) tx_state <= STOP;
                        else tx_bit_idx <= tx_bit_idx + 1'b1;
                    end else tx_cnt <= tx_cnt + 1'b1;
                end
                STOP: begin
                    tx_line <= 1'b1;
                    if (tx_cnt == CLKS_PER_BIT - 1) begin
                        tx_busy <= 1'b0;
                        tx_state <= IDLE;
                    end else tx_cnt <= tx_cnt + 1'b1;
                end
            endcase
        end
    end

    // Independent Receiver: samples physical tx_line ONLY (never reads tx_shift directly!)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rx_state <= IDLE; rx_valid <= 1'b0; rx_data <= 8'h00;
            rx_cnt <= 4'd0; rx_bit_idx <= 3'd0; rx_shift <= 8'h00;
        end else begin
            rx_valid <= 1'b0;
            case (rx_state)
                IDLE: begin
                    rx_cnt <= 4'd0;
                    rx_bit_idx <= 3'd0;
                    if (tx_line == 1'b0) rx_state <= START;
                end
                START: begin
                    if (rx_cnt == (CLKS_PER_BIT / 2) - 1) begin
                        if (tx_line == 1'b0) begin
                            rx_cnt <= 4'd0;
                            rx_state <= DATA;
                        end else begin
                            rx_state <= IDLE;
                        end
                    end else rx_cnt <= rx_cnt + 1'b1;
                end
                DATA: begin
                    if (rx_cnt == CLKS_PER_BIT - 1) begin
                        rx_cnt <= 4'd0;
                        rx_shift[rx_bit_idx] <= tx_line;
                        if (rx_bit_idx == 3'd7) rx_state <= STOP;
                        else rx_bit_idx <= rx_bit_idx + 1'b1;
                    end else rx_cnt <= rx_cnt + 1'b1;
                end
                STOP: begin
                    if (rx_cnt == CLKS_PER_BIT - 1) begin
                        if (tx_line == 1'b1) begin
                            rx_data <= rx_shift;
                            rx_valid <= 1'b1;
                        end
                        rx_cnt <= 4'd0;
                        rx_state <= IDLE;
                    end else rx_cnt <= rx_cnt + 1'b1;
                end
            endcase
        end
    end
endmodule
