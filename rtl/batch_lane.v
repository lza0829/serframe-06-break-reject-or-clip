// 合装钩（通关并卷裁定，非直通）：把一套多帧样本的成品 / 断流剔段 / 坏帧汇总成卷，
// 在 pack_close 合卷时按所选断流后处理口径给出整卷通过或判灭。
//
//   policy = 0  合装坏套连坐（batch_allred / break_halt 整份拒收）：
//               开卷后断流标记一旦出现（break_in_pack 锁存），或卷内存在与断流
//               无关的坏帧，整卷 reject=1、pack_pass=0、accepted_id 清零。
//   policy = 1  合装坏套摘名（batch_cutbad / break_clip 剔段仍交）：
//               断流段帧计入 cut_bytes 并从卷内摘名，不连累整卷；只要剔除后
//               仍有合法成品且没有非断流坏帧，pack_pass=1、reject=0、保留套号。
//
// 全部状态在时钟沿更新，综合无锁存器。
module batch_lane (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        policy,        // 0=整份拒收(连坐)  1=剔段仍交(摘名)
    input  wire [3:0]  pack_id,
    input  wire        pack_open,     // 开卷脉冲：清零本套计数与判定
    input  wire        pack_close,    // 合卷脉冲：产出最终判定
    input  wire        frame_tick,    // 一帧裁定事件（来自断流裁定钩 evt_valid）
    input  wire        frame_good,    // 该帧交出为合法成品（evt_accept）
    input  wire        frame_cut,     // 该帧属断流区间被剔（evt_cut）
    input  wire        break_mark,     // 粘性断流标记 break_seen
    output reg  [3:0]  accepted_id,   // 接受套号；判灭时为 4'd0
    output reg         reject,        // 本卷判灭（通关并卷红灯）
    output reg         pack_pass,     // 本卷通过（通关并卷绿灯）
    output reg  [7:0]  good_bytes,    // 成卷合法成品帧数
    output reg  [7:0]  cut_bytes,     // 断流段剔名帧数
    output reg  [7:0]  bad_bytes,     // 其余坏帧 / 连坐拦截帧数
    output reg         break_in_pack  // 本卷开卷后出现过断流标记
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            accepted_id   <= 4'd0;
            reject        <= 1'b0;
            pack_pass     <= 1'b0;
            good_bytes    <= 8'd0;
            cut_bytes     <= 8'd0;
            bad_bytes     <= 8'd0;
            break_in_pack <= 1'b0;
        end else if (pack_open) begin
            good_bytes    <= 8'd0;
            cut_bytes     <= 8'd0;
            bad_bytes     <= 8'd0;
            reject        <= 1'b0;
            pack_pass     <= 1'b0;
            break_in_pack <= 1'b0;
            accepted_id   <= pack_id;
        end else begin
            if (break_mark) break_in_pack <= 1'b1;

            if (frame_tick) begin
                if (frame_good) begin
                    if (good_bytes < 8'd255) good_bytes <= good_bytes + 8'd1;
                end else if (frame_cut) begin
                    if (cut_bytes < 8'd255) cut_bytes <= cut_bytes + 8'd1;
                end else begin
                    if (bad_bytes < 8'd255) bad_bytes <= bad_bytes + 8'd1;
                end
            end

            if (pack_close) begin
                if (policy === 1'b1) begin
                    // 剔段仍交：断流段已摘名，剩余合法帧成卷；无成品或另有坏帧才判灭。
                    if ((bad_bytes == 8'd0) && (good_bytes > 8'd0)) begin
                        pack_pass   <= 1'b1;
                        reject     <= 1'b0;
                        accepted_id <= pack_id;
                    end else begin
                        pack_pass   <= 1'b0;
                        reject     <= 1'b1;
                        accepted_id <= 4'd0;
                    end
                end else begin
                    // 整份拒收：断流成立即连坐判灭，或存在非断流坏帧同样判灭。
                    if (break_in_pack || (bad_bytes != 8'd0)) begin
                        pack_pass   <= 1'b0;
                        reject     <= 1'b1;
                        accepted_id <= 4'd0;
                    end else begin
                        pack_pass   <= 1'b1;
                        reject     <= 1'b0;
                        accepted_id <= pack_id;
                    end
                end
            end
        end
    end
endmodule
