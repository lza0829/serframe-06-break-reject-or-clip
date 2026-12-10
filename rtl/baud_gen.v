`include "uart_params.vh"
// 节拍发生：按分频吐出发送/采样沿
module baud_gen #(
    parameter integer DIV = `SF_BAUD_DIV
) (
    input  wire clk,
    input  wire rst_n,
    input  wire enable,
    output reg  tick
);
    reg [15:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt  <= 0;
            tick <= 1'b0;
        end else if (!enable) begin
            cnt  <= 0;
            tick <= 1'b0;
        end else if (cnt == DIV - 1) begin
            cnt  <= 0;
            tick <= 1'b1;
        end else begin
            cnt  <= cnt + 1'b1;
            tick <= 1'b0;
        end
    end
endmodule
