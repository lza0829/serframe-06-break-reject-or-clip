// 中途脉冲钩（空桩挂接，默认直通）
module mid_pulse (
    input  wire clk,
    input  wire rst_n,
    input  wire pulse_in,
    output wire pulse_out
);
    assign pulse_out = pulse_in;
endmodule
