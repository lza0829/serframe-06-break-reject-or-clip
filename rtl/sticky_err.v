// 粘错钩：默认不粘；策略空桩可改命运
module sticky_err (
    input  wire clk,
    input  wire rst_n,
    input  wire err_pulse,
    input  wire clear,
    output reg  sticky
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) sticky <= 1'b0;
        else if (clear) sticky <= 1'b0;
        else if (err_pulse) sticky <= 1'b1;
    end
endmodule
