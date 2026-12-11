"""断流后处理口径的唯一选择源与持久化。

两种口径与 policies/ 下的轴目录一一对应：

- allred  整份拒收：break_halt（断流整份拒收）+ batch_allred（合装坏套连坐）
- cutbad  剔段仍交：break_clip（断流只剔当拍）+ batch_cutbad（合装坏套摘名）

选择结果写入 ``policies/active_break_policy.txt``（docker-compose 中
./policies 以卷挂载，冷启动/容器重建后仍在），并追加 data/runs/policy_changes.log
审计行。环境变量 SERFRAME_BREAK_POLICY 仅用于单次对拍覆盖，优先级最高。
"""
from __future__ import annotations

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_FILE = ROOT / "policies" / "active_break_policy.txt"
AUDIT_LOG = ROOT / "data" / "runs" / "policy_changes.log"

DEFAULT_POLICY = "cutbad"

MODES: dict[str, dict[str, str]] = {
    "allred": {
        "key": "allred",
        "label": "整份拒收",
        "axes": "break_halt + batch_allred",
        "tagline": "断流整份拒收 · 合装坏套连坐",
        "rule": "断流标记一旦成立，后续不得再产出任何合法接收字节成品，通关并卷判灭。",
        "post_after_break": "无",
        "batch_verdict_for_break": "reject",
    },
    "cutbad": {
        "key": "cutbad",
        "label": "剔段仍交",
        "axes": "break_clip + batch_cutbad",
        "tagline": "断流只剔当拍 · 合装坏套摘名",
        "rule": "断流持续区间本身不计入接收字节；断流结束之后到来的合法帧照常交出收字，通关并卷不整份判灭。",
        "post_after_break": "有",
        "batch_verdict_for_break": "pass",
    },
}


def normalize(mode: str | None) -> str:
    if mode is None:
        raise ValueError("口径不能为空")
    key = str(mode).strip().lower()
    aliases = {
        "allred": "allred",
        "all_red": "allred",
        "reject_all": "allred",
        "halt": "allred",
        "整份拒收": "allred",
        "连坐": "allred",
        "cutbad": "cutbad",
        "cut_bad": "cutbad",
        "cut-bad": "cutbad",
        "clip": "cutbad",
        "keep": "cutbad",
        "剔段仍交": "cutbad",
        "摘名": "cutbad",
    }
    key = aliases.get(key, key)
    if key not in MODES:
        raise ValueError(f"未知断流口径: {mode!r}，可选 {sorted(MODES)}")
    return key


def persisted_policy() -> str | None:
    """读取落盘选择（不受环境变量影响）；文件缺失返回 None。"""
    try:
        txt = POLICY_FILE.read_text(encoding="utf-8").strip().lower()
    except FileNotFoundError:
        return None
    return txt if txt in MODES else None


def active_policy() -> str:
    """当前生效口径：环境变量覆盖 > 落盘选择 > 内置默认。"""
    env = os.environ.get("SERFRAME_BREAK_POLICY", "").strip().lower()
    if env:
        return normalize(env)
    saved = persisted_policy()
    return saved or DEFAULT_POLICY


def set_policy(mode: str, *, source: str = "api") -> str:
    """落盘切换口径并追加审计；返回落盘后的口径（冷启动后读到的就是它）。"""
    key = normalize(mode)
    POLICY_FILE.parent.mkdir(parents=True, exist_ok=True)
    POLICY_FILE.write_text(key + "\n", encoding="utf-8")
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')}\t{key}\tsource={source}\n")
    return key


def policy_payload() -> dict:
    active = active_policy()
    saved = persisted_policy()
    env = os.environ.get("SERFRAME_BREAK_POLICY", "").strip()
    return {
        "active": active,
        "persisted": saved or DEFAULT_POLICY,
        "env_override": env or None,
        "default": DEFAULT_POLICY,
        "modes": [MODES[k] for k in ("allred", "cutbad")],
        "file": str(POLICY_FILE.relative_to(ROOT)),
    }


def _main(argv: list[str]) -> int:
    if argv and argv[0] == "set" and len(argv) >= 2:
        key = set_policy(argv[1], source="cli")
        print(f"POLICY_SET {key} -> {POLICY_FILE}")
        return 0
    if argv and argv[0] == "resolve":
        print(active_policy())
        return 0
    print("usage: python -m harness.policy_store [resolve|set <allred|cutbad>]", file=__import__("sys").stderr)
    return 2


if __name__ == "__main__":
    import sys

    raise SystemExit(_main(sys.argv[1:]))
