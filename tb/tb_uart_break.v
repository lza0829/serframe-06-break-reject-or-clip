`timescale 1ns/1ps
module tb_uart_break;
    reg clk, rst_n, line;
    wire seen;
    wire [7:0] cnt;
    break_watch #(.HOLD(8)) dut (
        .clk(clk), .rst_n(rst_n), .line_in(line), .break_seen(seen), .hold_count(cnt)
    );
    initial clk = 0;
    always #1 clk = ~clk;
    initial begin
        rst_n = 0; line = 1;
        repeat (2) @(negedge clk); rst_n = 1;
        line = 0;
        repeat (20) @(negedge clk);
        if (!seen) begin $display("BREAK_FAIL"); $finish; end
        $display("BREAK_OK hold=%0d", cnt);
        $display("TB_PASS break");
        $finish;
    end
endmodule
