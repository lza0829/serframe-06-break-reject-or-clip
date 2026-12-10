// 奇偶单元：对外给出偶校验位；听边策略由空桩目录承接，默认偶
module parity_unit (
    input  wire [7:0] data,
    input  wire       odd_mode,
    output wire       parity_bit
);
    wire raw = ^data;
    assign parity_bit = odd_mode ? ~raw : raw;
endmodule
