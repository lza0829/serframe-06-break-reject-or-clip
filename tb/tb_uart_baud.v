`timescale 1ns/1ps
module tb_uart_baud;
    reg clk, rst_n, en;
    wire tick;
    integer ticks;
    baud_gen #(.DIV(4)) dut (.clk(clk), .rst_n(rst_n), .enable(en), .tick(tick));
    initial clk = 0;
    always #1 clk = ~clk;
    initial begin
        rst_n = 0; en = 0; ticks = 0;
        repeat (2) @(negedge clk); rst_n = 1; en = 1;
        repeat (40) begin
            @(posedge clk);
            if (tick) ticks = ticks + 1;
        end
        if (ticks < 8) begin $display("BAUD_FAIL ticks=%0d", ticks); $finish; end
        $display("BAUD_OK ticks=%0d", ticks);
        $display("TB_PASS baud");
        $finish;
    end
endmodule
