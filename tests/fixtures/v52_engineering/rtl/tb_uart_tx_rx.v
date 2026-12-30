`timescale 1ns/1ps
module tb_uart_tx_rx;
    reg clk = 0, rst_n = 0, tx_start = 0;
    reg [7:0] tx_data = 8'h00;
    wire tx_line, tx_busy, rx_valid;
    wire [7:0] rx_data;
    integer errs = 0, got = 0;

    uart_tx_rx #(.CLKS_PER_BIT(4)) dut (
        .clk(clk), .rst_n(rst_n), .tx_start(tx_start), .tx_data(tx_data),
        .tx_line(tx_line), .tx_busy(tx_busy), .rx_valid(rx_valid), .rx_data(rx_data)
    );
    always #5 clk = ~clk;

    task send_and_decode(input [7:0] b);
        integer c, bit_k;
        reg [7:0] decoded;
        reg saw_start, saw_stop, saw_rx;
        begin
            saw_start = 1'b0; saw_stop = 1'b0; saw_rx = 1'b0; decoded = 8'h00;
            @(negedge clk); tx_data = b; tx_start = 1'b1;
            @(negedge clk); tx_start = 1'b0;
            // Independent testbench UART waveform decoder over tx_line ONLY:
            for (c = 0; c < 12; c = c + 1) begin
                @(posedge clk); #1;
                if (tx_line === 1'b0) begin
                    saw_start = 1'b1;
                    c = 12;
                end
            end
            if (!saw_start) errs = errs + 1;
            repeat (3) @(posedge clk);
            for (bit_k = 0; bit_k < 8; bit_k = bit_k + 1) begin
                repeat (2) @(posedge clk); #1;
                decoded[bit_k] = tx_line;
                repeat (2) @(posedge clk);
            end
            repeat (2) @(posedge clk); #1;
            if (tx_line === 1'b1) saw_stop = 1'b1; else errs = errs + 1;
            if (decoded !== b) errs = errs + 1;
            for (c = 0; c < 12; c = c + 1) begin
                if (rx_valid) begin
                    saw_rx = 1'b1;
                    if (rx_data !== b) errs = errs + 1;
                end
                @(posedge clk); #1;
                if (rx_valid && !saw_rx) begin
                    saw_rx = 1'b1;
                    if (rx_data !== b) errs = errs + 1;
                end
                if (saw_rx) c = 12;
            end
            if (!saw_rx) errs = errs + 1;
            else got = got + 1;
        end
    endtask

    initial begin
        #12;
        if (tx_line !== 1'b1 || tx_busy !== 1'b0) errs = errs + 1;
        rst_n = 1;
        send_and_decode(8'hA5);
        send_and_decode(8'h3C);
        send_and_decode(8'h5A);
        if (got !== 3 || errs !== 0)
            $display("TEST_FAIL:uart_tx_rx:errs=%0d,got=%0d", errs, got);
        else
            $display("TEST_PASS:uart_tx_rx:3");
        $finish;
    end
endmodule
