// 合装钩：多套成帧合跑时挂接；默认透传套名计数
module batch_lane (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] pack_id,
    input  wire       pack_bad,
    output reg  [3:0] accepted_id,
    output reg        reject
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            accepted_id <= 4'd0;
            reject      <= 1'b0;
        end else begin
            reject      <= pack_bad;
            accepted_id <= pack_bad ? 4'd0 : pack_id;
        end
    end
endmodule
