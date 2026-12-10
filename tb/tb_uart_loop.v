`timescale 1ns/1ps
`include "uart_params.vh"
module tb_uart_loop;
    reg clk, rst_n, start;
    reg [7:0] din;
    wire line, tx_busy, tx_done, rx_busy, rx_done, ferr, perr, brk, sticky;
    wire [7:0] dout;

    uart_top dut (
        .clk(clk), .rst_n(rst_n), .tx_start(start), .tx_data(din),
        .use_parity(1'b1), .odd_mode(1'b0), .loopback(1'b1), .ext_line_in(1'b1),
        .line_out(line), .tx_busy(tx_busy), .tx_done(tx_done),
        .rx_data(dout), .rx_busy(rx_busy), .rx_done(rx_done),
        .frame_err(ferr), .parity_err(perr), .break_seen(brk), .sticky(sticky)
    );

    initial clk = 0;
    always #1 clk = ~clk;

    task send_byte;
        input [7:0] b;
        begin
            @(negedge clk);
            din = b; start = 1;
            @(negedge clk); start = 0;
            wait (rx_done);
            if (dout !== b || ferr || perr) begin
                $display("LOOP_FAIL got=%h expect=%h fe=%b pe=%b", dout, b, ferr, perr);
                $finish;
            end
            $display("LOOP_BYTE_OK %h", b);
        end
    endtask

    initial begin
        rst_n = 0; start = 0; din = 0;
        repeat (4) @(negedge clk);
        rst_n = 1;
        send_byte(8'hA5);
        send_byte(8'h3C);
        send_byte(8'h00);
        send_byte(8'hFF);
        $display("TB_PASS loopback");
        $finish;
    end
endmodule
