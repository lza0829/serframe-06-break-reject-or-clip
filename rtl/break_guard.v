// 断流区间守望：在 break_watch 的粘性断流标记之外，补出“断流区间进行中”与
// 一段长低的起止沿，供断流后成品裁定钩区分“断流段本身”与“断流结束后的合法帧”。
// break_seen 一旦达到门限即粘性置位（题面前提：断流标记本身已经成立），
// break_live 仅在当前这一段长低仍在持续时为高，线恢复高电平即结束本段。
// 全部状态都在时钟沿更新，无组合锁存。
module break_guard #(
    parameter integer HOLD = 12
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        line_in,
    output reg         break_seen,   // 断流标记（粘性：亮过即亮）
    output reg         break_live,   // 断流持续区间进行中
    output reg         break_fall,  // 同步后线出现下降沿（单拍脉冲）
    output reg         break_end,    // 一段断流结束、线恢复高（单拍脉冲）
    output reg  [7:0]  hold_count   // 当前连续低电平计数
);
    reg [2:0] sync;       // sync[0] 一级同步, sync[1] 二级电平, sync[2] 上一电平

    wire line_lvl  = sync[1];
    wire line_prev = sync[2];
    wire fall_ev   = line_prev && !line_lvl;
    wire rise_ev   = !line_prev && line_lvl;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync        <= 3'b111;
            hold_count  <= 8'd0;
            break_seen  <= 1'b0;
            break_live  <= 1'b0;
            break_fall  <= 1'b0;
            break_end   <= 1'b0;
        end else begin
            sync       <= {sync[1:0], line_in};
            break_fall <= fall_ev;
            break_end  <= rise_ev && break_live;

            if (line_lvl) begin
                // 线回到高：本段低电平结束
                hold_count <= 8'd0;
                break_live <= 1'b0;
            end else begin
                if (hold_count < 8'd255) hold_count <= hold_count + 8'd1;
                if (hold_count >= HOLD) begin
                    break_seen <= 1'b1;
                    break_live <= 1'b1;
                end
            end
        end
    end
endmodule
