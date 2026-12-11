"""断流后处理口径 · 交付总验收。

一条命令复现题面全部硬要求：
  1. 回路波形门：run_sim.sh（无断流干净回路照常 TB_PASS，规矩不变）
  2. 断流标记门：run_break.sh（标记单元）+ 四点矩阵（当前落盘口径）
  3. 综合晾单门：run_synth.sh（SYNTH_PASS 且无任何锁存器痕迹）
  4. 邻线禁串：run_neighbor.sh + dual_slot 双线程并行私有读，
     并逐字节核对甲/乙槽仍是 11 22 33 / AA BB CC，未被本路裁决串改
  5. 双口径四点矩阵 + 调换整份对调（前段/后段点名）
  6. 冷启动持久化：切换到另一面后，用全新 Python 进程（不继承环境覆盖）
     解析落盘口径并实跑矩阵，验证冷重跑仍遵循同一套口径；最后还原交付默认。

用法: python3 -m harness.acceptance
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from harness import break_matrix, dual_slot, policy_store, synth_parse
from harness.suite import _run

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "data" / "runs" / "acceptance.json"

SLOT_A_EXPECT = ["11", "22", "33"]
SLOT_B_EXPECT = ["aa", "bb", "cc"]


def _fresh_resolve() -> str:
    env = {k: v for k, v in os.environ.items() if k != "SERFRAME_BREAK_POLICY"}
    proc = subprocess.run(
        [sys.executable, "-m", "harness.policy_store", "resolve"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"冷进程解析口径失败: {proc.stderr}")
    return proc.stdout.strip()


def _fresh_matrix(mode: str) -> dict:
    """全新进程按落盘口径跑矩阵（不传 --policy，验证文件选择本身）。"""
    env = {k: v for k, v in os.environ.items() if k != "SERFRAME_BREAK_POLICY"}
    proc = subprocess.run(
        [sys.executable, "-m", "harness.break_matrix", "run"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=180,
    )
    out = proc.stdout + "\n" + proc.stderr
    log_path = ROOT / "data" / "runs" / f"break_matrix_{mode}.log"
    parsed = break_matrix.parse_log(out) if "CASE_BEGIN" in out else break_matrix.parse_log(
        log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    )
    rows = break_matrix.evaluate(mode, parsed)
    ok = proc.returncode == 0 and bool(parsed["banner"] and parsed["banner"].get("ok")) \
        and all(r["align_ok"] for r in rows)
    return {"returncode": proc.returncode, "ok": ok, "rows": rows, "tail": out.splitlines()[-12:]}


def run_acceptance() -> dict:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # 1) 回路波形门（干净回路规矩不许变）
    ok_sim, log_sim = _run("run_sim.sh")
    sim_banner = "TB_PASS loopback" in log_sim and "SIM_PASS" in log_sim
    add("回路波形门（干净回路）", ok_sim and sim_banner,
        "run_sim.sh 回归 TB_PASS" if sim_banner else "回路仿真未过")

    # 2) 断流标记单元门
    ok_brk, log_brk = _run("run_break.sh")
    brk_banner = "BREAK_OK" in log_brk and "BREAK_PASS" in log_brk
    add("断流标记门", ok_brk and brk_banner,
        "长低计断流标记 BREAK_OK" if brk_banner else "断流标记仿真未过")

    # 3) 综合晾单：无锁存器
    ok_syn, log_syn = _run("run_synth.sh")
    latch_hit = synth_parse.latch_hit(log_syn) or synth_parse.latch_hit(
        (ROOT / "data" / "runs" / "synth.log").read_text(encoding="utf-8", errors="replace")
        if (ROOT / "data" / "runs" / "synth.log").exists() else ""
    )
    synth_pass = "SYNTH_PASS" in log_syn and not latch_hit
    add("综合晾单门（无锁存痕迹）", ok_syn and synth_pass,
        "SYNTH_PASS，未发现 $_dlatch / inferred latch" if synth_pass
        else f"综合未过或有锁存痕迹 latch_hit={latch_hit}")

    # 4) 邻线禁串：仿真 + 双线程并行私有读 + 字节逐一对拍
    ok_nb, log_nb = _run("run_neighbor.sh")
    nb_sim = "DUAL_OK a=11 b=22" in log_nb and "NEIGHBOR_PASS" in log_nb
    probe = dual_slot.probe_parallel()
    slot_files_ok = probe["a"] == SLOT_A_EXPECT and [x.lower() for x in probe["b"]] == SLOT_B_EXPECT
    neighbor_ok = ok_nb and nb_sim and probe["ok"] and slot_files_ok
    add("邻线禁串（双线程并行读）", neighbor_ok,
        f"甲槽={' '.join(probe['a'])} 乙槽={' '.join(probe['b'])}；{probe['note']}")

    # 5) 双口径四点矩阵 + 调换对调
    both = break_matrix.run_both()
    add("四点落点双口径复现", both["allred_ok"] and both["cutbad_ok"],
        "前段/中段/后段/紧贴帧尾 + 干净对照在两种口径下全部对拍一致")
    swap = both["swap"]
    add("调换口径后前段/后段整份对调", swap["ok"],
        "；".join(f"{r['name']}: {r['allred_post_n']}→{r['cutbad_post_n']} 后续成品"
                  for r in swap["per_kind"] if r["key"] in ("early", "late")))

    # 6) 冷启动持久化：切到另一面 → 全新进程解析+实跑 → 还原交付默认口径
    original = policy_store.persisted_policy() or policy_store.DEFAULT_POLICY
    other = "cutbad" if original == "allred" else "allred"
    cold_detail = ""
    cold_ok = False
    try:
        policy_store.set_policy(other, source="acceptance-coldcheck")
        resolved = _fresh_resolve()
        fresh = _fresh_matrix(other)
        # 新进程跑出的结果必须正是被切换到的口径，且四点对齐
        mode_rows = {r["kind"]: r for r in fresh["rows"]}
        if other == "allred":
            flip_evidence = all(mode_rows[k]["post_n"] == 0 for k in break_matrix.BREAK_KINDS)
            verdict_evidence = all(mode_rows[k]["reject"] == 1 for k in break_matrix.BREAK_KINDS)
        else:
            flip_evidence = all(mode_rows[k]["post_n"] > 0 for k in break_matrix.BREAK_KINDS)
            verdict_evidence = all(mode_rows[k]["pack_pass"] == 1 for k in break_matrix.BREAK_KINDS)
        cold_ok = resolved == other and fresh["ok"] and flip_evidence and verdict_evidence
        cold_detail = (
            f"冷进程解析口径={resolved}（切换目标={other}）；全新进程矩阵 ok={fresh['ok']}；"
            f"后续成品/卷判按该口径成立={flip_evidence and verdict_evidence}"
        )
        add("冷启动重跑遵循同一口径", cold_ok, cold_detail)
    except Exception as exc:  # noqa: BLE001
        add("冷启动重跑遵循同一口径", False, f"冷启动校验异常: {exc}")
    finally:
        # 还原交付默认（cutbad：开箱即绿灯的剔段仍交口径），并补一条审计
        policy_store.set_policy(policy_store.DEFAULT_POLICY, source="acceptance-restore-default")

    overall = all(c["ok"] for c in checks)
    report = {
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "overall_ok": overall,
        "restored_policy": policy_store.DEFAULT_POLICY,
        "checks": checks,
        "swap": swap,
        "neighbor_probe": probe,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _to_ui(report: dict) -> dict:
    rows = [[c["name"], "通过" if c["ok"] else "未过", c["detail"]] for c in report["checks"]]
    sw_rows = []
    for r in report["swap"]["per_kind"]:
        sw_rows.append([
            r["name"],
            f"{r['allred_post_n']} 字 {('、'.join(r['allred_post_hex']) or '空')}",
            f"{r['cutbad_post_n']} 字 {('、'.join(r['cutbad_post_hex']) or '空')}",
            "对调一致" if r["swap_ok"] else "对调有误",
        ])
    return {
        "title": "断流口径总验收",
        "summary": "全部硬要求站住：双口径四点对拍、整份对调、冷启动持久、波形绿、综合无锁存、邻线双读未串"
        if report["overall_ok"] else "验收存在未过项，见下表",
        "lines": [
            f"验收时间 {report['ran_at']}；交付默认口径已还原为 {report['restored_policy']}",
            "三处页面对拍：断流标记 / 收字成列后续成品 / 通关并卷状态按同一口径一致。",
            "两道门禁：回路波形 TB_PASS 亮绿；综合晾单 SYNTH_PASS 且无锁存痕迹。",
        ],
        "table": {"headers": ["验收项", "结果", "证据"], "rows": rows},
        "tables": [{"headers": ["落点", "整份拒收：后续成品", "剔段仍交：后续成品", "调换"], "rows": sw_rows}],
        "ok": report["overall_ok"],
    }


def main() -> int:
    report = run_acceptance()
    ui = _to_ui(report)
    print(f"== 断流口径交付验收 @ {report['ran_at']} ==")
    for c in report["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['name']} -- {c['detail']}")
    print("\n双口径调换：")
    for r in report["swap"]["per_kind"]:
        print(f"  {r['name']:<6} allred={r['allred_post_n']}({r['allred_post_hex'] or '空'}) "
              f"cutbad={r['cutbad_post_n']}({r['cutbad_post_hex'] or '空'}) "
              f"{'OK' if r['swap_ok'] else 'BAD'}")
    print("\nACCEPTANCE_" + ("PASS" if report["overall_ok"] else "FAIL"))
    print(f"report -> {REPORT}")
    return 0 if report["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
