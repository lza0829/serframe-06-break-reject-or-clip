// 断流守望：线长期拉低计为一记断流
module break_watch #(
    parameter integer HOLD = 12
) (
    input  wire clk,
    input  wire rst_n,
    input  wire line_in,
    output reg  break_seen,
    output reg [7:0] hold_count
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            hold_count <= 8'd0;
            break_seen <= 1'b0;
        end else if (line_in) begin
            hold_count <= 8'd0;
        end else begin
            if (hold_count < 8'd255) hold_count <= hold_count + 1'b1;
            if (hold_count >= HOLD) break_seen <= 1'b1;
        end
    end
endmodule
