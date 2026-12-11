`timescale 1ns/1ps
// 断流后处理口径 · 四点落点矩阵（真实串行波形 + 真实裁定链）。
//
// 五个样本，每个样本独立硬复位、独立开/合卷：
//   kind=0 early  前段：序列首帧之前断流，断流后紧跟 E1/E2 两个合法帧
//   kind=1 mid    中段：B0/B1 之后断流，断流后紧跟 B2/B3
//   kind=2 late   后段：C0/C1/C2 之后断流，断流后紧跟 C3
//   kind=3 tail   紧贴帧尾：D0 收帧完成后立即拉低断流（零空闲间隙），随后 D1
//   kind=4 clean  无断流对照：A5/3C/55 全程干净
//
// 口径由 plusarg 选择：+POLICY=0 整份拒收(allred)，+POLICY=1 剔段仍交(cutbad)。
// 激励侧 uart_tx 与被测 uart_rx 共用同一个 baud_gen 节拍（与回路对读同构），
// 断流通过线选通器把送入接收侧的线强制拉低；邻路双线不在本 TB，由
// tb_neighbor_dual 与 dual_slot 双线程读独立守护。
module tb_break_matrix;
    reg clk = 1'b0;
    always #1 clk = ~clk;

    integer pol_int;
    reg     policy_sel;   // 0=整份拒收 1=剔段仍交

    reg         rst_n;
    reg         drv_start;
    reg [7:0]   drv_din;
    wire        drv_tick;
    wire        drv_line;
    wire        drv_busy;
    wire        drv_done;

    reg         break_force;
    wire        line_w = break_force ? 1'b0 : drv_line;

    // 收发共用节拍，保证驱动比特与接收采样同相（同 tb_uart_loop）。
    baud_gen u_baud (
        .clk(clk), .rst_n(rst_n), .enable(1'b1), .tick(drv_tick)
    );

    uart_tx u_drv_tx (
        .clk(clk), .rst_n(rst_n), .tick(drv_tick), .start(drv_start),
        .data(drv_din), .parity_bit(1'b0), .use_parity(1'b0),
        .busy(drv_busy), .line_out(drv_line), .done(drv_done)
    );

    wire        rx_busy, rx_done, rx_ferr, rx_perr;
    wire [7:0]  rx_data;
    uart_rx u_rx (
        .clk(clk), .rst_n(rst_n), .tick(drv_tick), .line_in(line_w),
        .use_parity(1'b0), .expect_odd(1'b0),
        .busy(rx_busy), .data(rx_data), .frame_err(rx_ferr),
        .parity_err(rx_perr), .done(rx_done)
    );

    // HOLD=28 个 clk（约 7 个比特格）：长于本矩阵任何合法帧的最长连续低电平
    // （最多约 5 格），短于断流段被接收器误框出的第一个坏帧完成时刻（约 10 格），
    // 使断流段坏帧在裁定前已打上 taint。
    wire        brk_seen, brk_live, brk_fall, brk_end;
    wire [7:0]  hold_cnt;
    break_guard #(.HOLD(28)) u_guard (
        .clk(clk), .rst_n(rst_n), .line_in(line_w),
        .break_seen(brk_seen), .break_live(brk_live),
        .break_fall(brk_fall), .break_end(brk_end), .hold_count(hold_cnt)
    );

    wire        dv, ev_valid, ev_accept, ev_cut, ev_bad, taint;
    wire [7:0]  dv_data, d_cnt, b_cnt;
    break_delivery u_gate (
        .clk(clk), .rst_n(rst_n), .policy(policy_sel),
        .rx_done(rx_done), .rx_data(rx_data),
        .rx_frame_err(rx_ferr), .rx_parity_err(rx_perr), .rx_busy(rx_busy),
        .break_seen(brk_seen), .break_live(brk_live),
        .deliver_valid(dv), .deliver_data(dv_data),
        .delivered_cnt(d_cnt), .blocked_cnt(b_cnt), .frame_taint(taint),
        .evt_valid(ev_valid), .evt_accept(ev_accept),
        .evt_cut(ev_cut), .evt_bad(ev_bad)
    );

    reg         pack_open, pack_close;
    wire [3:0]  acc_id;
    wire        rej, pass, bip;
    wire [7:0]  gcnt, ccnt, bcnt;
    batch_lane u_batch (
        .clk(clk), .rst_n(rst_n), .policy(policy_sel), .pack_id(4'h7),
        .pack_open(pack_open), .pack_close(pack_close),
        .frame_tick(ev_valid), .frame_good(ev_accept), .frame_cut(ev_cut),
        .break_mark(brk_seen),
        .accepted_id(acc_id), .reject(rej), .pack_pass(pass),
        .good_bytes(gcnt), .cut_bytes(ccnt), .bad_bytes(bcnt),
        .break_in_pack(bip)
    );

    // 仅统计“断流结束排空之后”窗口内交出的成品字节——这是两种口径的分叉度量。
    reg         phase_post;
    integer     post_n;
    reg [7:0]   post_hex [0:31];
    always @(posedge clk) begin
        if (!rst_n) post_n <= 0;
        else if (dv && phase_post) begin
            post_hex[post_n] <= dv_data;
            post_n <= post_n + 1;
        end
    end

    integer fail_count;

    task hard_reset;
        begin
            rst_n       = 1'b0;
            break_force = 1'b0;
            drv_start   = 1'b0;
            pack_open   = 1'b0;
            pack_close  = 1'b0;
            phase_post  = 1'b0;
            post_n      = 0;
            repeat (4) @(negedge clk);
            rst_n = 1'b1;
            repeat (2) @(negedge clk);
        end
    endtask

    task send_byte;
        input [7:0] b;
        begin
            @(negedge clk);
            drv_din   = b;
            drv_start = 1'b1;
            @(negedge clk);
            drv_start = 1'b0;
            wait (rx_done === 1'b1);
            @(negedge clk);
        end
    endtask

    // 注入一段足够长的断流（70 clk ≈ 17 比特格），结束后等接收侧把断流段
    // 误框出的坏帧全部收完并回到 IDLE，再允许后续合法帧进入统计窗口。
    task inject_break;
        input integer cycles;
        begin
            @(negedge clk);
            break_force = 1'b1;
            repeat (cycles) @(posedge clk);
            break_force = 1'b0;
            @(negedge clk);
        end
    endtask

    task wait_rx_idle;
        integer to;
        begin
            to = 0;
            while ((rx_busy === 1'b1) && (to < 256)) begin
                @(posedge clk);
                to = to + 1;
            end
            repeat (2) @(negedge clk);
        end
    endtask

    task run_case;
        input integer kind;
        integer i;
        integer exp_post;
        integer exp_reject;
        begin
            hard_reset();

            @(negedge clk);
            pack_open = 1'b1;
            @(negedge clk);
            pack_open = 1'b0;

            case (kind)
                0: begin // 前段：断流在序列最前
                    inject_break(70);
                    wait_rx_idle();
                    phase_post = 1'b1;
                    send_byte(8'hE1);
                    send_byte(8'hE2);
                end
                1: begin // 中段：两帧在前，两帧在后
                    send_byte(8'hB0);
                    send_byte(8'hB1);
                    inject_break(70);
                    wait_rx_idle();
                    phase_post = 1'b1;
                    send_byte(8'hB2);
                    send_byte(8'hB3);
                end
                2: begin // 后段：三帧在前，末帧在后
                    send_byte(8'hC5);
                    send_byte(8'hC1);
                    send_byte(8'hC2);
                    inject_break(70);
                    wait_rx_idle();
                    phase_post = 1'b1;
                    send_byte(8'hC3);
                end
                3: begin // 紧贴帧尾：D0 刚收完即拉低
                    send_byte(8'hD0);
                    inject_break(70);
                    wait_rx_idle();
                    phase_post = 1'b1;
                    send_byte(8'hD1);
                end
                4: begin // 无断流对照
                    phase_post = 1'b1;
                    send_byte(8'hA5);
                    send_byte(8'h3C);
                    send_byte(8'h55);
                end
                default: ;
            endcase

            repeat (8) @(posedge clk);
            @(negedge clk);
            pack_close = 1'b1;
            @(negedge clk);
            pack_close = 1'b0;
            repeat (3) @(posedge clk);

            $display("CASE_BEGIN kind=%0d policy=%0d", kind, policy_sel);
            $display("CASE_MARK kind=%0d break_mark=%0d break_live=%0d hold=%0d",
                     kind, brk_seen, brk_live, hold_cnt);
            $display("CASE_POST kind=%0d post_n=%0d delivered_cnt=%0d blocked_cnt=%0d",
                     kind, post_n, d_cnt, b_cnt);
            $write("CASE_HEX kind=%0d post_hex:", kind);
            for (i = 0; i < post_n; i = i + 1)
                $write(" %02h", post_hex[i]);
            $display("");
            $display("CASE_BATCH kind=%0d reject=%0d pass=%0d accepted=%04x good=%0d cut=%0d bad=%0d break_in_pack=%0d",
                     kind, rej, pass, acc_id, gcnt, ccnt, bcnt, bip);

            // 仿真内自带的口径 oracle，与 Python 侧独立对拍。
            if (kind == 4) begin
                if ((brk_seen !== 1'b0) || (post_n !== 3) ||
                    (rej !== 1'b0) || (pass !== 1'b1)) begin
                    $display("CASE_ALIGN kind=%0d align=FAIL reason=clean", kind);
                    fail_count = fail_count + 1;
                end else begin
                    $display("CASE_ALIGN kind=%0d align=OK", kind);
                end
            end else begin
                if (policy_sel == 1'b0) begin
                    exp_post = 0;
                    exp_reject = 1;
                end else begin
                    exp_reject = 0;
                    if (kind == 0) exp_post = 2;
                    else if (kind == 1) exp_post = 2;
                    else exp_post = 1; // kind 2 与 kind 3 都只有一帧后续
                end
                if ((brk_seen !== 1'b1) || (post_n !== exp_post) ||
                    (rej !== exp_reject[0]) ||
                    (pass !== (exp_reject ? 1'b0 : 1'b1))) begin
                    $display("CASE_ALIGN kind=%0d align=FAIL exp_post=%0d exp_reject=%0d",
                             kind, exp_post, exp_reject);
                    fail_count = fail_count + 1;
                end else begin
                    $display("CASE_ALIGN kind=%0d align=OK exp_post=%0d", kind, exp_post);
                end
            end
        end
    endtask

    initial begin
        pol_int = 0;
        if ($value$plusargs("POLICY=%d", pol_int)) ;
        policy_sel = pol_int[0];
        fail_count = 0;

        rst_n = 1'b0;
        break_force = 1'b0;
        drv_start = 1'b0;
        drv_din = 8'h00;
        pack_open = 1'b0;
        pack_close = 1'b0;
        phase_post = 1'b0;
        post_n = 0;
        repeat (4) @(negedge clk);
        rst_n = 1'b1;
        repeat (2) @(negedge clk);

        run_case(0);
        run_case(1);
        run_case(2);
        run_case(3);
        run_case(4);

        if (fail_count == 0) begin
            $display("MATRIX_PASS policy=%0d cases=5", policy_sel);
            $display("TB_PASS break_matrix policy=%0d", policy_sel);
        end else begin
            $display("MATRIX_FAIL policy=%0d fails=%0d", policy_sel, fail_count);
        end
        $finish;
    end
endmodule
