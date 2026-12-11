#!/bin/sh
# EDA 工具路径兜底：标准 Docker 镜像里 iverilog/yosys 已由 apt 装到 PATH；
# 在无 root 的开发容器里，若存在按 deb 解包到用户目录的工具链则补入 PATH。
# 用法：. "$(dirname "$0")/eda_env.sh"
if ! command -v iverilog >/dev/null 2>&1; then
    # 注意：循环内每次前置，列表顺序要让最终 PATH 中 eda-root11（已验证可用的
    # iverilog 11，模块目录已补符号链接）排在 eda-root（iverilog 12 解包前缀）之前。
    for d in /home/node/eda-root/usr/bin /home/node/eda-root11/usr/bin; do
        if [ -d "$d" ]; then
            PATH="$d:$PATH"
            export PATH
        fi
    done
    for l in /home/node/eda-root/usr/lib/x86_64-linux-gnu \
             /home/node/eda-root/lib/x86_64-linux-gnu \
             /home/node/eda-root11/usr/lib/x86_64-linux-gnu; do
        if [ -d "$l" ]; then
            if [ -n "${LD_LIBRARY_PATH:-}" ]; then
                LD_LIBRARY_PATH="$l:$LD_LIBRARY_PATH"
            else
                LD_LIBRARY_PATH="$l"
            fi
            export LD_LIBRARY_PATH
        fi
    done
fi
