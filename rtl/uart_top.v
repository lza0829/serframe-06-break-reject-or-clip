`include "uart_params.vh"
// 合装顶层：节拍 + 发送 + 接收 + 奇偶 + 断流守望/裁定 + 双线邻路 + 合装并卷。
// break_policy 选择断流后处理口径：0=整份拒收(连坐)，1=剔段仍交(摘名)。
// pack_open/pack_close 由合装激励按套给出开卷/合卷脉冲；不接时旧回路行为不变
// （干净回路无断流，两种口径下都照常通过）。
module uart_top #(
    parameter integer BREAK_HOLD = 12
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       tx_start,
    input  wire [7:0] tx_data,
    input  wire       use_parity,
    input  wire       odd_mode,
    input  wire       loopback,
    input  wire       ext_line_in,
    input  wire       break_policy,
    input  wire       pack_open,
    input  wire       pack_close,
    output wire       line_out,
    output wire       tx_busy,
    output wire       tx_done,
    output wire [7:0] rx_data,
    output wire       rx_busy,
    output wire       rx_done,
    output wire       frame_err,
    output wire       parity_err,
    output wire       break_seen,
    output wire       break_active,
    output wire       sticky,
    // 断流后成品裁定与合装并卷的观测口
    output wire       deliver_valid,
    output wire [7:0] deliver_data,
    output wire [7:0] delivered_cnt,
    output wire [7:0] blocked_cnt,
    output wire       batch_pass,
    output wire       batch_reject,
    output wire [3:0] accepted_id,
    output wire [7:0] batch_good,
    output wire [7:0] batch_cut,
    output wire [7:0] batch_bad,
    output wire       break_in_pack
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
    wire       frame_taint;
    wire       evt_valid, evt_accept, evt_cut, evt_bad;

    break_guard #(.HOLD(BREAK_HOLD)) u_brk (
        .clk(clk), .rst_n(rst_n), .line_in(line_rx),
        .break_seen(break_seen), .break_live(break_active),
        .break_fall(), .break_end(), .hold_count(hold_count)
    );

    break_delivery u_deliver (
        .clk(clk), .rst_n(rst_n), .policy(break_policy),
        .rx_done(rx_done), .rx_data(rx_data),
        .rx_frame_err(frame_err), .rx_parity_err(parity_err),
        .rx_busy(rx_busy), .break_seen(break_seen), .break_live(break_active),
        .deliver_valid(deliver_valid), .deliver_data(deliver_data),
        .delivered_cnt(delivered_cnt), .blocked_cnt(blocked_cnt),
        .frame_taint(frame_taint),
        .evt_valid(evt_valid), .evt_accept(evt_accept),
        .evt_cut(evt_cut), .evt_bad(evt_bad)
    );

    sticky_err u_sticky (
        .clk(clk), .rst_n(rst_n),
        .err_pulse(frame_err | parity_err), .clear(1'b0), .sticky(sticky)
    );

    // 邻路双线：两路始终独立直通，绝不受本路断流裁决影响（邻线禁串）。
    dual_lane u_dual (
        .clk(clk), .rst_n(rst_n), .a_in(tx_data), .b_in(rx_data),
        .a_out(lane_a), .b_out(lane_b)
    );

    batch_lane u_batch (
        .clk(clk), .rst_n(rst_n), .policy(break_policy),
        .pack_id(4'd1), .pack_open(pack_open), .pack_close(pack_close),
        .frame_tick(evt_valid), .frame_good(evt_accept), .frame_cut(evt_cut),
        .break_mark(break_seen),
        .accepted_id(accepted_id), .reject(batch_reject), .pack_pass(batch_pass),
        .good_bytes(batch_good), .cut_bytes(batch_cut), .bad_bytes(batch_bad),
        .break_in_pack(break_in_pack)
    );
endmodule
