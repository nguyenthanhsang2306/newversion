`timescale 1ns/1ps
module tb_axis_pipe;
    reg clk = 0, rst_n = 0, s_valid = 0, s_last = 0, m_ready = 0;
    reg [15:0] s_data = 16'h0000;
    wire s_ready, m_valid, m_last;
    wire [15:0] m_data;
    integer errs = 0;

    axis_pipe #(.DATA_W(16)) dut (
        .clk(clk), .rst_n(rst_n),
        .s_valid(s_valid), .s_ready(s_ready), .s_data(s_data), .s_last(s_last),
        .m_valid(m_valid), .m_ready(m_ready), .m_data(m_data), .m_last(m_last)
    );
    always #5 clk = ~clk;

    initial begin
        #12;
        if (m_valid !== 1'b0 || s_ready !== 1'b1) errs = errs + 1;
        rst_n = 1; m_ready = 0;
        // Beat 1 accepted while downstream stalled; second beat held STABLE per AXI-Stream handshake!
        @(negedge clk); s_valid = 1; s_data = 16'h1122; s_last = 1'b0;
        @(posedge clk); #1;
        if (!m_valid || m_data !== 16'h1122 || s_ready !== 1'b0) errs = errs + 1;
        // Present beat 2 cleanly (s_valid=1, s_ready=0) and keep TDATA/TLAST invariant during stall
        @(negedge clk); s_valid = 1; s_data = 16'h3344; s_last = 1'b1;
        @(posedge clk); #1;
        if (!m_valid || m_data !== 16'h1122 || s_ready !== 1'b0) errs = errs + 1;
        @(posedge clk); #1;
        if (!m_valid || m_data !== 16'h1122 || s_ready !== 1'b0) errs = errs + 1;
        // Release downstream ready -> consumes beat 1 and captures held beat 2 on same handshake
        @(negedge clk); m_ready = 1;
        @(posedge clk); #1;
        if (!m_valid || m_data !== 16'h3344 || m_last !== 1'b1) errs = errs + 1;
        // Drain beat 2
        @(negedge clk); s_valid = 0; m_ready = 1;
        @(posedge clk); #1;
        if (m_valid !== 1'b0 || s_ready !== 1'b1) errs = errs + 1;

        if (errs == 0)
            $display("TEST_PASS:axis_pipe:backpressure");
        else
            $display("TEST_FAIL:axis_pipe:%0d", errs);
        $finish;
    end
endmodule
