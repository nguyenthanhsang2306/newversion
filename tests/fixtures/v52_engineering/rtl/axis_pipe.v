`timescale 1ns/1ps
module axis_pipe #(parameter DATA_W = 16) (
    input  wire clk,
    input  wire rst_n,
    input  wire s_valid,
    output wire s_ready,
    input  wire [DATA_W-1:0] s_data,
    input  wire s_last,
    output reg  m_valid,
    input  wire m_ready,
    output reg  [DATA_W-1:0] m_data,
    output reg  m_last
);
    assign s_ready = !m_valid || m_ready;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m_valid <= 1'b0; m_data <= {DATA_W{1'b0}}; m_last <= 1'b0;
        end else if (s_ready) begin
            m_valid <= s_valid;
            if (s_valid) begin
                m_data <= s_data;
                m_last <= s_last;
            end
        end
    end
endmodule
