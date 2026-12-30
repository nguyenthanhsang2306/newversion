`timescale 1ns/1ps
module fsm_seq_detector (
    input  wire clk,
    input  wire rst_n,
    input  wire din,
    output reg  detected
);
    localparam S0 = 2'd0, S1 = 2'd1, S2 = 2'd2, S3 = 2'd3;
    reg [1:0] state, next_state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else        state <= next_state;
    end

    always @(*) begin
        next_state = S0;
        detected = 1'b0;
        case (state)
            S0: next_state = din ? S1 : S0;
            S1: next_state = din ? S1 : S2;
            S2: next_state = din ? S3 : S0;
            S3: begin
                next_state = din ? S1 : S2;
                detected = din ? 1'b1 : 1'b0; // Mealy overlap "1011"
            end
            default: next_state = S0;
        endcase
    end
endmodule
