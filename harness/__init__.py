"""串帧观测 harness 包。

在没有 root、也没有把 iverilog/yosys 装进系统 PATH 的运行环境里，若本机存在
按 deb 解包到用户目录的工具链，则把它补进 PATH/LD_LIBRARY_PATH。标准
Docker 镜像（Dockerfile.api 已 apt 安装 iverilog/yosys）中这些目录不存在，
本引导为空操作。
"""
from __future__ import annotations

import os
from pathlib import Path

_EDA_BIN_DIRS = [
    "/home/node/eda-root11/usr/bin",
    "/home/node/eda-root/usr/bin",
]
_EDA_LIB_DIRS = [
    "/home/node/eda-root/usr/lib/x86_64-linux-gnu",
    "/home/node/eda-root/lib/x86_64-linux-gnu",
    "/home/node/eda-root11/usr/lib/x86_64-linux-gnu",
]


def _bootstrap_eda_path() -> None:
    if os.name != "posix":
        return
    if Path("/usr/bin/iverilog").exists() or _which("iverilog"):
        # 系统 PATH 已能找到 iverilog；仍补充 yosys 可能需要的本地库（若存在）。
        pass
    extra_path = [p for p in _EDA_BIN_DIRS if Path(p).is_dir()]
    if extra_path:
        cur = os.environ.get("PATH", "")
        merged = ":".join(extra_path + [cur]) if cur else ":".join(extra_path)
        os.environ["PATH"] = merged
    extra_lib = [p for p in _EDA_LIB_DIRS if Path(p).is_dir()]
    if extra_lib:
        cur_lib = os.environ.get("LD_LIBRARY_PATH", "")
        merged_lib = ":".join(extra_lib + [cur_lib]) if cur_lib else ":".join(extra_lib)
        os.environ["LD_LIBRARY_PATH"] = merged_lib


def _which(name: str) -> str | None:
    for d in os.environ.get("PATH", "").split(os.pathsep):
        cand = Path(d) / name
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


_bootstrap_eda_path()
