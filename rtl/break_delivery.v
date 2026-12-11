// 断流后成品裁定钩（断流旁路钩，非直通）：
// 对 uart_rx 每一个收帧事件按所选断流后处理口径裁定是否交出合法接收字节。
//
//   policy = 0  整份拒收（allred / break_halt）：
//               break_seen 是粘性断流标记，一旦成立，本套之后任何合法帧都不再
//               产生 deliver_valid 成品，阻断计数累加。
//   policy = 1  剔段仍交（cutbad / break_clip）：
//               只有接收过程中撞上断流持续区间（frame_taint）或本身带
//               成帧/奇偶错误的帧被剔除；断流结束之后到来的合法帧照常交出。
//
// 断流区间本身的长低会被 uart_rx 当成一串起始位/坏帧，这些帧由 frame_taint
// 与 frame_err 双重拦下，绝不计入接收成品。
//
// 所有输出均为时钟沿寄存器，无组合锁存。
module break_delivery (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        policy,        // 0=整份拒收  1=剔段仍交
    input  wire        rx_done,        // uart_rx 的单拍收帧脉冲
    input  wire [7:0]  rx_data,
    input  wire        rx_frame_err,
    input  wire        rx_parity_err,
    input  wire        rx_busy,
    input  wire        break_seen,     // 粘性断流标记
    input  wire        break_live,     // 断流区间进行中
    output reg         deliver_valid,  // 成品交出单拍脉冲（与 evt_accept 同拍）
    output reg  [7:0]  deliver_data,
    output reg  [7:0]  delivered_cnt,  // 本复位周期内交出成品数（饱和）
    output reg  [7:0]  blocked_cnt,    // 被口径/错误/断流段拦下的帧数（饱和）
    output reg         frame_taint,    // 当前帧接收期间曾落入断流区间
    // 每帧裁定事件（rx_done 之后一拍有效），供合装钩汇总成卷
    output reg         evt_valid,
    output reg         evt_accept,     // 该帧作为成品交出
    output reg         evt_cut,         // 该帧属断流段被剔
    output reg         evt_bad          // 该帧带成帧/奇偶错误
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            deliver_valid <= 1'b0;
            deliver_data  <= 8'd0;
            delivered_cnt <= 8'd0;
            blocked_cnt   <= 8'd0;
            frame_taint   <= 1'b0;
            evt_valid     <= 1'b0;
            evt_accept    <= 1'b0;
            evt_cut       <= 1'b0;
            evt_bad       <= 1'b0;
        end else begin
            deliver_valid <= 1'b0;
            evt_valid     <= 1'b0;
            evt_accept    <= 1'b0;
            evt_cut       <= 1'b0;
            evt_bad       <= 1'b0;

            // 帧进行中若断流区间仍在持续，给本帧打上断流段印记；
            // 收帧裁定当拍清印记（裁定使用旧值）。
            if (rx_done) begin
                frame_taint <= 1'b0;
            end else if (rx_busy && break_live) begin
                frame_taint <= 1'b1;
            end

            if (rx_done) begin
                // 先分类：落入断流区间的帧（含断流长低被接收成的坏帧）整段剔名，
                // 再判普通成帧/奇偶错误，最后才是口径拦截与合法交出。
                if (frame_taint) begin
                    evt_valid  <= 1'b1;
                    evt_cut    <= 1'b1;
                    if (blocked_cnt < 8'd255) blocked_cnt <= blocked_cnt + 8'd1;
                end else if (rx_frame_err || rx_parity_err) begin
                    evt_valid  <= 1'b1;
                    evt_bad    <= 1'b1;
                    if (blocked_cnt < 8'd255) blocked_cnt <= blocked_cnt + 8'd1;
                end else if (policy !== 1'b1 && break_seen) begin
                    // 整份拒收口径：断流标记既已成立，后续合法帧一律不再产出成品。
                    evt_valid  <= 1'b1;
                    evt_bad    <= 1'b0; // 不是线坏，是口径连坐拦截
                    if (blocked_cnt < 8'd255) blocked_cnt <= blocked_cnt + 8'd1;
                end else begin
                    // 剔段仍交（或无断流）：合法帧正常交出收字。
                    evt_valid     <= 1'b1;
                    evt_accept    <= 1'b1;
                    deliver_valid <= 1'b1;
                    deliver_data  <= rx_data;
                    if (delivered_cnt < 8'd255)
                        delivered_cnt <= delivered_cnt + 8'd1;
                end
            end
        end
    end
endmodule
