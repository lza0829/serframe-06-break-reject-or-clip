from __future__ import annotations

import subprocess
from pathlib import Path

from harness import break_matrix, dual_slot, frame_table, policy_store, synth_parse, wave_parse

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def _run(script: str) -> tuple[bool, str]:
    path = ROOT / "scripts" / script
    RUNS.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["sh", str(path)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )
    text = ((proc.stdout or "") + chr(10) + (proc.stderr or "")).strip()
    return proc.returncode == 0, text


def catalog_view() -> dict:
    names = (ROOT / "data" / "fixtures" / "scenario_names.txt").read_text(
        encoding="utf-8"
    ).splitlines()
    return {
        "title": "线册首页",
        "summary": f"已装夹具 {len(names)} 套，覆盖回路、奇偶、节拍、断流、邻线与合装",
        "lines": [
            "本册主骨是异步成帧，不是队列满空，也不是行场像素窗。",
            "夹具只作现象样本；通关要仿真、综合晾单与页面对拍同时站住。",
        ],
        "table": {
            "headers": ["序号", "夹具"],
            "rows": [[str(i), n] for i, n in enumerate(names, 1)],
        },
        "ok": True,
    }


def run_tx_wave() -> dict:
    ok, log = _run("run_sim.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-12:]
    return {
        "title": "发沿线拍",
        "summary": "发送沿与回路字节已对齐" if ok else "发沿线拍未过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [["回路激励", "通过" if ok else "失败"], ["标记", wave_parse.sim_banner()]],
        },
        "ok": ok,
    }


def rx_view() -> dict:
    rows = frame_table.byte_rows()
    sim_log = RUNS / "sim.log"
    sim_ok = sim_log.exists() and "TB_PASS" in sim_log.read_text(
        encoding="utf-8", errors="replace"
    )
    # 收字成列页的第二张表：四点落点“断流后有无后续成品”按当前口径独立对拍。
    matrix = break_matrix.run_active()
    mode_meta = policy_store.MODES[matrix["mode"]]
    return {
        "title": "收字成列",
        "summary": (
            "上半表为干净回路收字列（TB_PASS 规矩不变）；下半表按当前断流口径【"
            + mode_meta["label"]
            + "】核对四点落点的后续成品有无与字节。"
        ),
        "lines": [
            "成列只展示可读字节与过否，不甩原始结构包。",
            f"当前口径：{mode_meta['axes']}；{mode_meta['rule']}",
            f"断流矩阵对拍：{'MATRIX_PASS，五点全对齐' if matrix['ok'] else '存在对拍有误'}。",
        ],
        "table": {"headers": ["字节", "期望"], "rows": rows},
        "tables": [
            {
                "caption": "断流后有无后续成品（与断流标记页、通关并卷页同一口径）",
                **break_matrix.rx_matrix_table(matrix),
            }
        ],
        "ok": bool(sim_ok and matrix["ok"]),
    }


def edges_view() -> dict:
    return {
        "title": "起止格位",
        "summary": "起位拉低、止位拉高是成帧边界",
        "lines": [
            "起位必须能在线上看到一段低电平。",
            "止位回到高电平；毛刺命运由听边策略决定，题面不点名空桩。",
        ],
        "table": {
            "headers": ["格位", "对外观感"],
            "rows": [["起位", "拉低开帧"], ["数据位", "低位先出"], ["止位", "拉高收束"]],
        },
        "ok": True,
    }


def parity_view() -> dict:
    ok, log = _run("run_parity.sh")
    return {
        "title": "奇偶裁定",
        "summary": "奇偶夹具已跑通" if ok else "奇偶裁定未过",
        "lines": [ln for ln in log.splitlines() if ln.strip()][-10:] or ["（无输出）"],
        "table": {
            "headers": ["用例", "数据", "期望"],
            "rows": frame_table.parity_rows(),
        },
        "ok": ok,
    }


def baud_view() -> dict:
    ok, log = _run("run_baud.sh")
    return {
        "title": "节拍疏密",
        "summary": "节拍发生器吐沿正常" if ok else "节拍疏密未过",
        "lines": [ln for ln in log.splitlines() if ln.strip()][-8:] or ["（无输出）"],
        "ok": ok,
    }


def break_view() -> dict:
    # 标记单元门（break_watch/tb_uart_break：长低计断流 BREAK_OK）+ 脚本内嵌四点矩阵。
    gate_ok, gate_log = _run("run_break.sh")
    marker_gate = gate_ok and "BREAK_OK" in gate_log and "BREAK_PASS" in gate_log
    matrix = break_matrix.run_active()
    panel = break_matrix.panel_from_result(matrix)
    mode_meta = policy_store.MODES[matrix["mode"]]
    panel["summary"] = (
        panel["summary"]
        + f" 断流标记单元仿真门（run_break.sh）：{'BREAK_OK/BREAK_PASS 亮绿' if marker_gate else '未过' }。"
    )
    panel["lines"] = [
        f"断流标记单元门：{'长低计断流 BREAK_OK + BREAK_PASS' if marker_gate else 'run_break.sh 未通过'}",
        *panel["lines"],
        *[ln for ln in gate_log.splitlines() if "BREAK_" in ln or "MATRIX_PASS" in ln][-4:],
    ]
    # 收字成列口径的“有无后续成品”专表，随本页一并给出，保证三处页面对拍同源。
    panel["tables"] = [
        {
            "caption": "收字成列视角：断流后后续收字（当前口径 " + mode_meta["label"] + "）",
            **break_matrix.rx_matrix_table(matrix),
        }
    ]
    panel["marker_gate_ok"] = marker_gate
    panel["ok"] = bool(panel["ok"]) and marker_gate
    return panel


def swap_view() -> dict:
    """同一编译产物跑两种口径，输出整份对调对照表与两侧四点全表。"""
    summ = break_matrix.run_both()
    sw = summ["swap"]
    rows = [
        [
            r["name"],
            f"{r['allred_post_n']} 字（{'、'.join(r['allred_post_hex']) or '空'}）·卷判 reject={r['allred_reject']}",
            f"{r['cutbad_post_n']} 字（{'、'.join(r['cutbad_post_hex']) or '空'}）·卷判 reject={r['cutbad_reject']}",
            "整份对调一致" if r["swap_ok"] else "对调有误",
        ]
        for r in sw["per_kind"]
    ]
    return {
        "title": "双口径整份对调",
        "summary": (
            "同一份“断流之后紧跟合法帧”的四点样本：整份拒收侧后续成品全空、套卷判灭；"
            "剔段仍交侧后续合法字节全部交出、套卷成卷。前段与后段点名整份对调。"
            if summ["ok"] else "双口径对调存在未过项，见下表。"
        ),
        "lines": [
            f"前段/后段点名对调：{sw['named_early_late']}",
            "调换方式：scripts/set_break_policy.sh allred|cutbad，或页面口径开关（落盘持久化）。",
            "冷启动后读取 policies/active_break_policy.txt，仍遵循同一口径（见一键总验收）。",
        ],
        "table": {
            "headers": ["落点样本", "整份拒收 allred：后续成品/卷判", "剔段仍交 cutbad：后续成品/卷判", "调换"],
            "rows": rows,
        },
        "tables": [
            {"caption": "整份拒收（POLICY=0）四点全表", **break_matrix.matrix_table(summ["results"]["allred"])},
            {"caption": "剔段仍交（POLICY=1）四点全表", **break_matrix.matrix_table(summ["results"]["cutbad"])},
        ],
        "ok": bool(summ["ok"]),
    }


def loop_view() -> dict:
    return {
        "title": "回路对读",
        "summary": wave_parse.sim_banner(),
        "lines": [
            "发送线折回接收后，字节列必须对得上。",
            "对拍与发沿线拍、收字成列同边，缺一未完成。",
        ],
        "table": {"headers": ["序号", "夹具", "状态"], "rows": wave_parse.scenario_rows()},
        "ok": "已绿" in wave_parse.sim_banner(),
    }


def neighbor_view() -> dict:
    ok_n, log = _run("run_neighbor.sh")
    probe = dual_slot.probe_parallel()
    ok = ok_n and probe["ok"]
    return {
        "title": "邻线禁串",
        "summary": probe["note"] if ok else "邻线禁串未过",
        "lines": [
            f"甲槽：{' '.join(probe['a'])}",
            f"乙槽：{' '.join(probe['b'])}",
            *[ln for ln in log.splitlines() if ln.strip()][-6:],
        ],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["双线旁路激励", "通过" if ok_n else "失败"],
                ["双线程私有读", "分开" if probe["ok"] else "串改"],
            ],
        },
        "ok": ok,
    }


def run_synth() -> dict:
    ok, log = _run("run_synth.sh")
    status = synth_parse.synth_status()
    latch_hit = synth_parse.latch_hit(log) if log else status["latch_hit"]
    ok = ok and (not latch_hit) and ("SYNTH_PASS" in log)
    return {
        "title": "综合晾单",
        "summary": "未发现锁存器痕迹" if ok else "综合晾单未过",
        "lines": [ln for ln in log.splitlines() if ln.strip()][-10:] or status["lines"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["综合脚本", "通过" if ok else "失败"],
                ["锁存器痕迹", "有" if latch_hit else "无"],
            ],
        },
        "ok": ok,
    }


def run_suite() -> dict:
    a = run_tx_wave()
    b = run_synth()
    c = neighbor_view()
    # 第四合取项：当前持久化口径下的四点矩阵三处对拍（两种口径各自都应自洽）。
    matrix = break_matrix.run_active()
    pol = policy_store.policy_payload()
    meta = next(m for m in pol["modes"] if m["key"] == pol["active"])
    policy_align = bool(matrix["ok"])
    if pol["active"] == "allred":
        policy_line = (
            "断流口径=整份拒收：四处断流套卷通关并卷均判灭、断流后无成品"
            "（口径使然；矩阵对拍一致即该项过关），干净对照仍绿灯。"
        )
    else:
        policy_line = (
            "断流口径=剔段仍交：四处断流套卷均成卷，断流后合法字节照常交出；"
            "干净对照仍绿灯。"
        )
    ok = bool(a.get("ok") and b.get("ok") and c.get("ok") and policy_align)
    return {
        "title": "通关并卷",
        "summary": (
            "回路波形、综合晾单（无锁存）、邻线禁串（双线程并行读）与断流口径三处对拍同时站住"
            if ok else "通关并卷未齐，见各分项与下表"
        ),
        "lines": [
            f"发沿线拍（干净回路规矩不变）：{'过' if a.get('ok') else '未过'}",
            f"综合晾单（SYNTH_PASS 且无锁存痕迹）：{'过' if b.get('ok') else '未过'}",
            f"邻线禁串（双线程并行读甲/乙槽）：{'过' if c.get('ok') else '未过'}",
            f"断流口径对拍【{meta['label']} · {meta['axes']}】：{'一致' if policy_align else '有误'}",
            policy_line,
            "缺任一页则整笔未完成；切换口径后本表与断流标记/收字成列同步换口径。",
        ],
        "table": {
            "headers": ["合取项", "结果"],
            "rows": [
                ["发沿线拍（干净回路 TB_PASS）", "过" if a.get("ok") else "未过"],
                ["综合晾单（无锁存痕迹）", "过" if b.get("ok") else "未过"],
                ["邻线禁串（双线程并行读，槽数据未串改）", "过" if c.get("ok") else "未过"],
                [f"断流口径三处对拍（{meta['label']}）", "对拍一致" if policy_align else "对拍有误"],
            ],
        },
        "tables": [
            {"caption": f"断流合装卷判明细 · 当前口径【{meta['label']}】", **break_matrix.matrix_table(matrix)}
        ],
        "policy": pol,
        "ok": ok,
    }


def guide_view() -> dict:
    return {
        "title": "入门说明",
        "summary": "串帧观测面使用约定",
        "lines": [
            "页面只展示中文摘要、表格与短备忘，不会弹出原始结构包。",
            "先看线册首页，再按需跑发沿线拍、奇偶裁定、节拍疏密、断流标记。",
            "通关并卷要求多页同时过关；综合晾单必须无锁存痕迹。",
            "菜单不用英文缩写或实验室速记词。",
        ],
        "ok": True,
    }
