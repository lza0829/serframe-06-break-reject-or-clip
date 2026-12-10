`include "uart_params.vh"
// 合装顶层：节拍 + 发送 + 接收 + 奇偶 + 断流 + 四只空钩
module uart_top (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       tx_start,
    input  wire [7:0] tx_data,
    input  wire       use_parity,
    input  wire       odd_mode,
    input  wire       loopback,
    input  wire       ext_line_in,
    output wire       line_out,
    output wire       tx_busy,
    output wire       tx_done,
    output wire [7:0] rx_data,
    output wire       rx_busy,
    output wire       rx_done,
    output wire       frame_err,
    output wire       parity_err,
    output wire       break_seen,
    output wire       sticky
);
    wire tick;
    wire parity_bit;
    wire line_rx;
    wire mid_p;
    wire [7:0] lane_a, lane_b;

    baud_gen u_baud (
        .clk(clk), .rst_n(rst_n), .enable(1'b1), .tick(tick)
    );

    parity_unit u_par (
        .data(tx_data), .odd_mode(odd_mode), .parity_bit(parity_bit)
    );

    uart_tx u_tx (
        .clk(clk), .rst_n(rst_n), .tick(tick), .start(tx_start),
        .data(tx_data), .parity_bit(parity_bit), .use_parity(use_parity),
        .busy(tx_busy), .line_out(line_out), .done(tx_done)
    );

    assign line_rx = loopback ? line_out : ext_line_in;

    mid_pulse u_mid (
        .clk(clk), .rst_n(rst_n), .pulse_in(tx_start), .pulse_out(mid_p)
    );

    uart_rx u_rx (
        .clk(clk), .rst_n(rst_n), .tick(tick), .line_in(line_rx),
        .use_parity(use_parity), .expect_odd(odd_mode),
        .busy(rx_busy), .data(rx_data), .frame_err(frame_err),
        .parity_err(parity_err), .done(rx_done)
    );

    wire [7:0] hold_count;
    wire [3:0] accepted_id;
    wire       batch_reject;

    break_watch u_brk (
        .clk(clk), .rst_n(rst_n), .line_in(line_rx), .break_seen(break_seen),
        .hold_count(hold_count)
    );

    sticky_err u_sticky (
        .clk(clk), .rst_n(rst_n),
        .err_pulse(frame_err | parity_err), .clear(1'b0), .sticky(sticky)
    );

    dual_lane u_dual (
        .clk(clk), .rst_n(rst_n), .a_in(tx_data), .b_in(rx_data),
        .a_out(lane_a), .b_out(lane_b)
    );

    batch_lane u_batch (
        .clk(clk), .rst_n(rst_n), .pack_id(4'd1), .pack_bad(1'b0),
        .accepted_id(accepted_id), .reject(batch_reject)
    );
endmodule
