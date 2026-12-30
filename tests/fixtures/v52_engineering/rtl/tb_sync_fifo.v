`timescale 1ns/1ps
module tb_sync_fifo;
    reg clk = 0, rst_n = 0, wr_en = 0, rd_en = 0;
    reg [7:0] din = 8'h00;
    wire [7:0] dout;
    wire full, empty;
    wire [2:0] count;
    integer errs = 0;
    integer i;

    sync_fifo #(.DATA_W(8), .DEPTH(4)) dut (
        .clk(clk), .rst_n(rst_n), .wr_en(wr_en), .rd_en(rd_en),
        .din(din), .dout(dout), .full(full), .empty(empty), .count(count)
    );
    always #5 clk = ~clk;

    initial begin
        #12;
        if (!empty || full || count !== 3'd0) errs = errs + 1;
        rst_n = 1;
        for (i = 0; i < 4; i = i + 1) begin
            @(negedge clk); wr_en = 1; din = 8'hA0 + i[7:0];
        end
        @(negedge clk); wr_en = 0; #1;
        if (!full || empty || count !== 3'd4) errs = errs + 1;
        // Simultaneous read & write when full: pops A0, writes B0, count stays 4
        @(negedge clk); wr_en = 1; rd_en = 1; din = 8'hB0;
        @(posedge clk); #1;
        if (dout !== 8'hA0 || count !== 3'd4 || !full) errs = errs + 1;
        @(negedge clk); wr_en = 0; rd_en = 0;
        // Drain A1..A3, B0
        for (i = 1; i < 4; i = i + 1) begin
            @(negedge clk); rd_en = 1;
            @(posedge clk); #1;
            if (dout !== (8'hA0 + i[7:0])) errs = errs + 1;
        end
        @(negedge clk); rd_en = 1;
        @(posedge clk); #1;
        if (dout !== 8'hB0) errs = errs + 1;
        @(negedge clk); rd_en = 0; #1;
        if (!empty || full || count !== 3'd0) errs = errs + 1;
        if (errs == 0)
            $display("TEST_PASS:sync_fifo:10");
        else
            $display("TEST_FAIL:sync_fifo:%0d", errs);
        $finish;
    end
endmodule
