"""四点落点断流矩阵的编译、仿真、解析与三处页面对拍。

被以下入口复用：
- scripts/run_break_matrix.sh [allred|cutbad]   跑当前（或指定）口径
- scripts/verify_break_policy.sh                 双口径 + 整份对调 + 冷启动
- harness.suite 的断流标记 / 收字成列 / 通关并卷页面视图
- backend /api/break、/api/policy、/api/verify
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from harness import policy_store

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
FIX = ROOT / "data" / "fixtures"
VVP = RUNS / "break_matrix.vvp"
JSON_STORE = RUNS / "break_matrix.json"

MATRIX_RTL = [
    "rtl/baud_gen.v",
    "rtl/uart_tx.v",
    "rtl/uart_rx.v",
    "rtl/break_guard.v",
    "rtl/break_delivery.v",
    "rtl/batch_lane.v",
]
MATRIX_TB = "tb/tb_break_matrix.v"

# kind 与 tb_break_matrix.v 中的落点编号一一对应；cut_post 是剔段仍交口径下
# 断流结束后必须交出的合法帧字节（顺序即线上顺序）。
CASES: list[dict] = [
    {
        "kind": 0, "key": "early", "name": "前段",
        "where": "断流落在序列前段、首帧之前",
        "cut_post": [0xE1, 0xE2],
    },
    {
        "kind": 1, "key": "mid", "name": "中段",
        "where": "断流落在序列中段（B0/B1 之后，B2/B3 之前）",
        "cut_post": [0xB2, 0xB3],
    },
    {
        "kind": 2, "key": "late", "name": "后段",
        "where": "断流落在序列后段（C5/C1/C2 之后，C3 之前）",
        "cut_post": [0xC3],
    },
    {
        "kind": 3, "key": "tail", "name": "紧贴帧尾",
        "where": "断流紧贴 D0 帧止位尾部、零空闲间隙",
        "cut_post": [0xD1],
    },
    {
        "kind": 4, "key": "clean", "name": "无断流对照",
        "where": "全程无断流的干净回路（A5/3C/55）",
        "clean_bytes": [0xA5, 0x3C, 0x55],
    },
]
BREAK_KINDS = [c["kind"] for c in CASES if c["kind"] != 4]

_RE_MARK = re.compile(r"CASE_MARK kind=(\d+) break_mark=(\d+) break_live=(\d+) hold=(\d+)")
_RE_POST = re.compile(r"CASE_POST kind=(\d+) post_n=(\d+) delivered_cnt=(\d+) blocked_cnt=(\d+)")
_RE_HEX = re.compile(r"CASE_HEX kind=(\d+) post_hex:(.*)")
_RE_BATCH = re.compile(
    r"CASE_BATCH kind=(\d+) reject=(\d+) pass=(\d+) accepted=([0-9a-fA-F]+) "
    r"good=(\d+) cut=(\d+) bad=(\d+) break_in_pack=(\d+)"
)
_RE_ALIGN = re.compile(r"CASE_ALIGN kind=(\d+) align=(OK|FAIL)(?: exp_post=(\d+))?")
_RE_PASS = re.compile(r"MATRIX_PASS policy=(\d+) cases=(\d+)")
_RE_FAIL = re.compile(r"MATRIX_FAIL policy=(\d+) fails=(\d+)")


class MatrixError(RuntimeError):
    pass


def _run_cmd(cmd: list[str], timeout: int = 180) -> tuple[int, str]:
    proc = subprocess.run(
        cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout
    )
    return proc.returncode, (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")


def build_vvp() -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    cmd = ["iverilog", "-g2012", "-I", "rtl", "-o", str(VVP), *MATRIX_RTL, MATRIX_TB]
    code, log = _run_cmd(cmd)
    if code != 0 or not VVP.exists():
        raise MatrixError("断流矩阵编译失败:\n" + log[-4000:])
    return VVP


def parse_log(log: str) -> dict[int, dict]:
    cases: dict[int, dict] = {}
    for line in log.splitlines():
        m = _RE_MARK.search(line)
        if m:
            k = int(m.group(1))
            cases.setdefault(k, {})["marker"] = int(m.group(2))
            cases[k]["live"] = int(m.group(3))
            cases[k]["hold"] = int(m.group(4))
            continue
        m = _RE_POST.search(line)
        if m:
            k = int(m.group(1))
            cases.setdefault(k, {}).update(
                post_n=int(m.group(2)),
                delivered_cnt=int(m.group(3)),
                blocked_cnt=int(m.group(4)),
            )
            continue
        m = _RE_HEX.search(line)
        if m:
            k = int(m.group(1))
            hexes = [tok.lower() for tok in m.group(2).split() if tok.strip()]
            cases.setdefault(k, {})["post_hex"] = hexes
            continue
        m = _RE_BATCH.search(line)
        if m:
            k = int(m.group(1))
            cases.setdefault(k, {}).update(
                reject=int(m.group(2)),
                pack_pass=int(m.group(3)),
                accepted_id=m.group(4).upper().zfill(4),
                good=int(m.group(5)),
                cut=int(m.group(6)),
                bad=int(m.group(7)),
                break_in_pack=int(m.group(8)),
            )
            continue
        m = _RE_ALIGN.search(line)
        if m:
            k = int(m.group(1))
            cases.setdefault(k, {})["tb_align"] = m.group(2) == "OK"
            if m.group(3) is not None:
                cases[k]["tb_exp_post"] = int(m.group(3))
    banner = None
    mp = _RE_PASS.search(log)
    if mp:
        banner = {"ok": True, "policy_int": int(mp.group(1)), "cases": int(mp.group(2))}
    mf = _RE_FAIL.search(log)
    if mf:
        banner = {"ok": False, "policy_int": int(mf.group(1)), "fails": int(mf.group(2))}
    return {"cases": cases, "banner": banner}


def evaluate(mode: str, parsed: dict) -> list[dict]:
    """以 Python 侧口径模型独立对拍，返回每个样本的对齐结果。"""
    mode = policy_store.normalize(mode)
    cut = mode == "cutbad"
    out: list[dict] = []
    for plan in CASES:
        k = plan["kind"]
        obs = parsed["cases"].get(k, {})
        row = {
            "kind": k,
            "key": plan["key"],
            "name": plan["name"],
            "where": plan["where"],
            "marker": obs.get("marker"),
            "post_n": obs.get("post_n"),
            "post_hex": obs.get("post_hex", []),
            "reject": obs.get("reject"),
            "pack_pass": obs.get("pack_pass"),
            "accepted_id": obs.get("accepted_id"),
            "good": obs.get("good"),
            "cut": obs.get("cut"),
            "bad": obs.get("bad"),
            "break_in_pack": obs.get("break_in_pack"),
            "tb_align": obs.get("tb_align", False),
        }
        if k == 4:
            expected_hex = [f"{b:02x}" for b in plan["clean_bytes"]]
            row["expect_marker"] = 0
            row["expect_post_n"] = len(expected_hex)
            row["expect_hex"] = expected_hex
            row["expect_reject"] = 0
            row["expect_pass"] = 1
        else:
            expected_hex = [f"{b:02x}" for b in plan["cut_post"]] if cut else []
            row["expect_marker"] = 1
            row["expect_post_n"] = len(expected_hex)
            row["expect_hex"] = expected_hex
            row["expect_reject"] = 0 if cut else 1
            row["expect_pass"] = 1 if cut else 0

        checks = {
            "marker_ok": row["marker"] == row["expect_marker"],
            "post_count_ok": row["post_n"] == row["expect_post_n"],
            "post_hex_ok": row["post_hex"] == row["expect_hex"],
            "verdict_ok": row["reject"] == row["expect_reject"]
            and row["pack_pass"] == row["expect_pass"],
            "tb_align_ok": bool(row["tb_align"]),
        }
        row["checks"] = checks
        row["align_ok"] = all(checks.values())
        out.append(row)
    return out


def run_mode(mode: str, *, vvp: Path | None = None, save: bool = True) -> dict:
    """编译（若需要）并运行指定口径，解析、对拍、落盘。"""
    mode = policy_store.normalize(mode)
    policy_int = 1 if mode == "cutbad" else 0
    if vvp is None:
        vvp = build_vvp()
    code, log = _run_cmd(["vvp", str(vvp), f"+POLICY={policy_int}"], timeout=120)
    (RUNS / f"break_matrix_{mode}.log").write_text(log, encoding="utf-8")
    parsed = parse_log(log)
    rows = evaluate(mode, parsed)
    banner_ok = bool(parsed["banner"] and parsed["banner"].get("ok"))
    result = {
        "mode": mode,
        "label": policy_store.MODES[mode]["label"],
        "policy_int": policy_int,
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "vvp_exit": code,
        "banner_ok": banner_ok,
        "ok": code == 0 and banner_ok and all(r["align_ok"] for r in rows),
        "cases": rows,
        "log_tail": [ln for ln in log.splitlines() if ln.strip()][-40:],
    }
    if save:
        _merge_store(mode, result)
    return result


def _merge_store(mode: str, result: dict) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    try:
        store = json.loads(JSON_STORE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        store = {"generated_at": None, "runs": {}}
    store["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    store["active_policy"] = policy_store.active_policy()
    store.setdefault("runs", {})[mode] = {k: v for k, v in result.items() if k != "log_tail"}
    JSON_STORE.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def load_store() -> dict:
    try:
        return json.loads(JSON_STORE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"runs": {}}


def run_active() -> dict:
    return run_mode(policy_store.active_policy())


def run_both() -> dict:
    """同一编译产物跑两种口径，并做“调换后整份对调”判定。"""
    vvp = build_vvp()
    results = {m: run_mode(m, vvp=vvp) for m in ("allred", "cutbad")}
    swap = check_swap(results["allred"], results["cutbad"])
    summary = {
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "allred_ok": results["allred"]["ok"],
        "cutbad_ok": results["cutbad"]["ok"],
        "swap": swap,
        "ok": results["allred"]["ok"] and results["cutbad"]["ok"] and swap["ok"],
        "results": results,
    }
    (RUNS / "break_matrix_both.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def _case_map(result: dict) -> dict[int, dict]:
    return {r["kind"]: r for r in result["cases"]}


def check_swap(allred: dict, cutbad: dict) -> dict:
    """两种口径下同一批四点样本的后续成品必须截然不同；
    题目点名前段(kind=0)与后段(kind=2)必须整份对调，其余落点同样贯彻。"""
    a = _case_map(allred)
    c = _case_map(cutbad)
    per_kind = []
    ok = True
    for plan in CASES:
        k = plan["kind"]
        if k == 4:
            continue
        ar_n = a[k]["post_n"]
        cu_n = c[k]["post_n"]
        ar_hex = a[k]["post_hex"]
        cu_hex = c[k]["post_hex"]
        # allred 必须无后续成品；cutbad 必须有且等于计划字节
        flipped = (ar_n == 0 and ar_hex == [] and cu_n > 0 and cu_hex ==
                   [f"{b:02x}" for b in plan["cut_post"]])
        verdict_flip = (a[k]["reject"] == 1 and c[k]["reject"] == 0)
        kind_ok = flipped and verdict_flip and a[k]["align_ok"] and c[k]["align_ok"]
        ok = ok and kind_ok
        per_kind.append({
            "kind": k, "key": plan["key"], "name": plan["name"],
            "allred_post_n": ar_n, "allred_post_hex": ar_hex,
            "cutbad_post_n": cu_n, "cutbad_post_hex": cu_hex,
            "allred_reject": a[k]["reject"], "cutbad_reject": c[k]["reject"],
            "swap_ok": kind_ok,
        })
    named = {row["key"]: row["swap_ok"] for row in per_kind if row["key"] in ("early", "late")}
    return {"ok": ok and all(named.values()), "per_kind": per_kind, "named_early_late": named}


# ---------------------------------------------------------------------------
# 页面视图（只回 title/summary/lines/table，不甩原始结构包）
# ---------------------------------------------------------------------------

def matrix_table(result: dict) -> dict:
    mode_meta = policy_store.MODES[result["mode"]]
    rows = []
    for r in result["cases"]:
        if r["kind"] == 4:
            post_cell = "、".join(r["post_hex"]) if r["post_hex"] else "无"
            expect_cell = "干净全交"
            verdict_cell = "绿灯通过" if r["pack_pass"] == 1 else "判灭"
            mark_cell = "无断流"
        else:
            post_cell = "无后续成品" if r["post_n"] == 0 else "、".join(r["post_hex"])
            expect_cell = "无" if result["mode"] == "allred" else "、".join(r["expect_hex"])
            if result["mode"] == "allred":
                verdict_cell = "整卷判灭" if r["reject"] == 1 else "异常放行"
            else:
                verdict_cell = "剔段成卷" if r["pack_pass"] == 1 else "异常判灭"
            mark_cell = "亮" if r["marker"] == 1 else "未亮"
        align_cell = "对拍一致" if r["align_ok"] else "对拍有误"
        rows.append([r["name"], mark_cell, post_cell, expect_cell, verdict_cell, align_cell])
    return {
        "headers": ["落点样本", "断流标记", "断流后交出收字", "本口径期望", "通关并卷", "三处对拍"],
        "rows": rows,
    }


def panel_from_result(result: dict) -> dict:
    """把一次矩阵运行结果装配成页面 Panel（title/summary/lines/table/ok）。"""
    mode = result["mode"]
    meta = policy_store.MODES[mode]
    n_break = len(BREAK_KINDS)
    aligned = result["ok"]
    if mode == "allred":
        summary = (
            f"当前口径【{meta['label']}】：{n_break} 处落点断流标记全亮，"
            "断流后无任何后续成品，通关并卷按口径判灭；无断流对照维持绿灯。"
            if aligned else f"【{meta['label']}】矩阵对拍有误，详见下表。"
        )
    else:
        summary = (
            f"当前口径【{meta['label']}】：{n_break} 处落点断流标记全亮，"
            "断流段不计收字，断流后合法帧全部照常交出，通关并卷不整份判灭；"
            "无断流对照维持绿灯。"
            if aligned else f"【{meta['label']}】矩阵对拍有误，详见下表。"
        )
    if mode == "allred":
        verdict_line = "卷判对齐：四处断流合装套的通关并卷状态均为【判灭】（reject=1/pass=0），后续成品列全空——这是整份拒收口径的正确行为。"
    else:
        verdict_line = "卷判对齐：四处断流合装套均【成卷】（pass=1/reject=0），断流区间的两帧假帧只计 cut 不占收字。"
    lines = [
        f"口径轴：{meta['axes']}（选择持久化于 policies/active_break_policy.txt）",
        meta["rule"],
        verdict_line,
        f"仿真横幅：{'MATRIX_PASS ' + str(result['policy_int']) if result['banner_ok'] else 'MATRIX_FAIL'}",
        "四处落点：前段 / 中段 / 后段 / 紧贴帧尾，外加无断流对照，同口径贯彻。",
    ]
    return {
        "title": "断流标记",
        "summary": summary,
        "lines": lines,
        "table": matrix_table(result),
        "ok": aligned,
        "policy": policy_store.policy_payload(),
        "result": _public_result(result),
    }


def matrix_view(mode: str | None = None) -> dict:
    mode = mode or policy_store.active_policy()
    result = run_mode(mode)
    return panel_from_result(result)


def rx_matrix_table(result: dict) -> dict:
    """收字成列页使用：聚焦有无后续成品这一列。"""
    rows = []
    for r in result["cases"]:
        if r["kind"] == 4:
            got = "、".join(r["post_hex"])
            rows.append([r["name"], "无", got, "、".join(r["expect_hex"]),
                         "齐" if r["post_hex"] == r["expect_hex"] else "缺"])
        else:
            got = "（空）" if r["post_n"] == 0 else "、".join(r["post_hex"])
            exp = "（空）" if not r["expect_hex"] else "、".join(r["expect_hex"])
            rows.append([
                r["name"],
                "亮" if r["marker"] == 1 else "灭",
                got,
                exp,
                "一致" if r["post_hex"] == r["expect_hex"] else "不一致",
            ])
    return {"headers": ["落点样本", "断流标记", "实测后续收字", "口径期望后续收字", "对拍"], "rows": rows}


def _public_result(result: dict) -> dict:
    return {
        "mode": result["mode"],
        "ok": result["ok"],
        "cases": [
            {
                "kind": r["kind"], "key": r["key"], "name": r["name"],
                "marker": r["marker"], "post_n": r["post_n"],
                "post_hex": r["post_hex"], "reject": r["reject"],
                "pack_pass": r["pack_pass"], "align_ok": r["align_ok"],
            }
            for r in result["cases"]
        ],
    }


def _cli(argv: list[str]) -> int:
    if not argv or argv[0] in ("run", "matrix"):
        mode = None
        both = False
        i = 1
        while i < len(argv):
            if argv[i] == "--policy" and i + 1 < len(argv):
                mode = argv[i + 1]; i += 2
            elif argv[i] == "--both":
                both = True; i += 1
            else:
                mode = argv[i]; i += 1
        if both:
            summ = run_both()
            print_report(summ)
            return 0 if summ["ok"] else 1
        result = run_mode(mode) if mode else run_active()
        print_mode_report(result)
        return 0 if result["ok"] else 1
    if argv[0] == "verify-both":
        summ = run_both()
        print_report(summ)
        return 0 if summ["ok"] else 1
    print("usage: python -m harness.break_matrix run [--policy allred|cutbad] [--both]", file=sys.stderr)
    return 2


def print_mode_report(result: dict) -> None:
    meta = policy_store.MODES[result["mode"]]
    print(f"== 断流四点矩阵 · {meta['label']}（{result['mode']}, POLICY={result['policy_int']}）==")
    print(f"{'落点':<8}{'标记':<6}{'后续字数':<8}{'后续字节':<22}{'卷判':<10}{'对拍'}")
    for r in result["cases"]:
        post = "、".join(r["post_hex"]) if r["post_hex"] else "—"
        if r["kind"] == 4:
            verdict = "通过" if r["pack_pass"] == 1 else "判灭"
            mark = "无断流"
        else:
            mark = "亮" if r["marker"] == 1 else "灭"
            verdict = "判灭" if r["reject"] == 1 else "成卷"
        print(f"{r['name']:<8}{mark:<6}{r['post_n']:<8}{post:<22}{verdict:<10}"
              f"{'OK' if r['align_ok'] else 'FAIL'}")
    print("MATRIX_" + ("PASS" if result["ok"] else "FAIL"))


def print_report(summ: dict) -> None:
    print("== 双口径对拍与整份调换 ==")
    for mode in ("allred", "cutbad"):
        print_mode_report(summ["results"][mode])
    sw = summ["swap"]
    print("\n-- 调换检查（同一批样本，口径换到另一面）--")
    for row in sw["per_kind"]:
        print(f"  {row['name']:<6} allred 后续={row['allred_post_n']} {row['allred_post_hex'] or '空'} "
              f"卷判reject={row['allred_reject']} | cutbad 后续={row['cutbad_post_n']} "
              f"{row['cutbad_post_hex'] or '空'} reject={row['cutbad_reject']} "
              f"-> {'对调一致' if row['swap_ok'] else '对调有误'}")
    print(f"前段/后段点名对调: {sw['named_early_late']}")
    print("SWAP_" + ("PASS" if sw["ok"] else "FAIL"))
    print("BREAK_POLICY_" + ("VERIFY_PASS" if summ["ok"] else "VERIFY_FAIL"))


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
