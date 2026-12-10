`timescale 1ns/1ps
module tb_uart_parity;
    reg clk, rst_n, start, use_par, odd_mode;
    reg [7:0] din;
    wire line, tx_busy, tx_done, rx_busy, rx_done, ferr, perr, brk, sticky;
    wire [7:0] dout;

    uart_top dut (
        .clk(clk), .rst_n(rst_n), .tx_start(start), .tx_data(din),
        .use_parity(use_par), .odd_mode(odd_mode), .loopback(1'b1), .ext_line_in(1'b1),
        .line_out(line), .tx_busy(tx_busy), .tx_done(tx_done),
        .rx_data(dout), .rx_busy(rx_busy), .rx_done(rx_done),
        .frame_err(ferr), .parity_err(perr), .break_seen(brk), .sticky(sticky)
    );

    initial clk = 0;
    always #1 clk = ~clk;

    initial begin
        rst_n = 0; start = 0; din = 8'h55; use_par = 1; odd_mode = 0;
        repeat (4) @(negedge clk); rst_n = 1;
        @(negedge clk); start = 1; @(negedge clk); start = 0;
        wait (rx_done);
        if (perr) begin $display("PARITY_FAIL unexpectedly"); $finish; end
        $display("PARITY_OK even");
        odd_mode = 1; din = 8'h12;
        @(negedge clk); start = 1; @(negedge clk); start = 0;
        wait (rx_done);
        if (perr) begin $display("PARITY_FAIL odd path"); $finish; end
        $display("PARITY_OK odd");
        $display("TB_PASS parity");
        $finish;
    end
endmodule
