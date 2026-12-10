// 双线旁路钩：邻线禁串用；默认两路独立直通
module dual_lane (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a_in,
    input  wire [7:0] b_in,
    output wire [7:0] a_out,
    output wire [7:0] b_out
);
    assign a_out = a_in;
    assign b_out = b_in;
endmodule
