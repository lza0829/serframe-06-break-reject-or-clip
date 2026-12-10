`include "uart_params.vh"
// 接收采样：找下降起位后中位采样
module uart_rx (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       tick,
    input  wire       line_in,
    input  wire       use_parity,
    input  wire       expect_odd,
    output reg        busy,
    output reg [7:0]  data,
    output reg        frame_err,
    output reg        parity_err,
    output reg        done
);
    reg [3:0] state;
    reg [7:0] shift;
    reg [3:0] bit_idx;
    reg       saw_start;
    reg       sample_par;

    localparam S_IDLE  = 4'd0;
    localparam S_START = 4'd1;
    localparam S_DATA  = 4'd2;
    localparam S_PAR   = 4'd3;
    localparam S_STOP  = 4'd4;

    wire calc_par = expect_odd ? ~(^shift) : ^(shift);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state      <= S_IDLE;
            busy       <= 1'b0;
            data       <= 8'h00;
            frame_err  <= 1'b0;
            parity_err <= 1'b0;
            done       <= 1'b0;
            shift      <= 8'h00;
            bit_idx    <= 4'd0;
            saw_start  <= 1'b0;
            sample_par <= 1'b0;
        end else begin
            done <= 1'b0;
            case (state)
                S_IDLE: begin
                    busy <= 1'b0;
                    if (!line_in) begin
                        busy      <= 1'b1;
                        saw_start <= 1'b1;
                        bit_idx   <= 4'd0;
                        state     <= S_START;
                    end
                end
                S_START: if (tick) begin
                    // 中位应仍为低
                    if (line_in) begin
                        frame_err <= 1'b1;
                        busy      <= 1'b0;
                        state     <= S_IDLE;
                    end else state <= S_DATA;
                end
                S_DATA: if (tick) begin
                    shift <= {line_in, shift[7:1]};
                    if (bit_idx == 4'd7) begin
                        bit_idx <= 4'd0;
                        state   <= use_parity ? S_PAR : S_STOP;
                    end else bit_idx <= bit_idx + 1'b1;
                end
                S_PAR: if (tick) begin
                    sample_par <= line_in;
                    state      <= S_STOP;
                end
                S_STOP: if (tick) begin
                    frame_err  <= (line_in != 1'b1);
                    parity_err <= use_parity ? (sample_par != calc_par) : 1'b0;
                    data       <= shift;
                    done       <= 1'b1;
                    busy       <= 1'b0;
                    state      <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
