`include "uart_params.vh"
// 发送移位：起位 + 数据 + 校验 + 止位
module uart_tx (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       tick,
    input  wire       start,
    input  wire [7:0] data,
    input  wire       parity_bit,
    input  wire       use_parity,
    output reg        busy,
    output reg        line_out,
    output reg        done
);
    reg [3:0]  state;
    reg [7:0]  shift;
    reg [3:0]  bit_idx;
    reg        par_lat;

    localparam S_IDLE  = 4'd0;
    localparam S_START = 4'd1;
    localparam S_DATA  = 4'd2;
    localparam S_PAR   = 4'd3;
    localparam S_STOP  = 4'd4;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state    <= S_IDLE;
            busy     <= 1'b0;
            line_out <= 1'b1;
            done     <= 1'b0;
            shift    <= 8'h00;
            bit_idx  <= 4'd0;
            par_lat  <= 1'b0;
        end else begin
            done <= 1'b0;
            case (state)
                S_IDLE: begin
                    line_out <= 1'b1;
                    busy     <= 1'b0;
                    if (start) begin
                        shift    <= data;
                        par_lat  <= parity_bit;
                        bit_idx  <= 4'd0;
                        busy     <= 1'b1;
                        line_out <= 1'b0; // 立刻拉低起位，方便接收侧对齐
                        state    <= S_START;
                    end
                end
                S_START: if (tick) begin
                    // 起位持续一个节拍后进入数据位
                    line_out <= shift[0];
                    shift    <= {1'b0, shift[7:1]};
                    bit_idx  <= 4'd1;
                    state    <= S_DATA;
                end
                S_DATA: if (tick) begin
                    line_out <= shift[0];
                    shift    <= {1'b0, shift[7:1]};
                    if (bit_idx == 4'd7) begin
                        bit_idx <= 4'd0;
                        state   <= use_parity ? S_PAR : S_STOP;
                    end else bit_idx <= bit_idx + 1'b1;
                end
                S_PAR: if (tick) begin
                    line_out <= par_lat;
                    state    <= S_STOP;
                end
                S_STOP: if (tick) begin
                    line_out <= 1'b1;
                    busy     <= 1'b0;
                    done     <= 1'b1;
                    state    <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
