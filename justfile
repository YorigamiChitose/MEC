# MEC 顶层入口。**只在仓库根执行**（日期目录内不直接调 just）。
# 依赖：仓库根 pyproject.toml + 唯一虚拟环境 .venv/。
set shell := ["bash", "-euo", "pipefail", "-c"]

# 列出所有 recipe
default:
    @just --list

# 新建实验日期目录（省略 date 则用今天，格式 yy-mm-dd）
new date=`date +%y-%m-%d`:
    mkdir -p {{date}}/{raw,code-draft/output,code-final/output,docs}
    cp 26-12-02/.gitignore {{date}}/.gitignore
    cp 26-12-02/justfile {{date}}/justfile
    chmod a-w {{date}}/raw/* 2>/dev/null || true
    @echo "created {{date}}/ -> 按需修改 {{date}}/justfile 的 run，再补 docs/README.md 与 INDEX.md"

# 同步项目唯一虚拟环境（任意目录，装到仓库根 .venv）；额外参数透传给 uv
# 例：just sync --upgrade
sync *args:
    uv sync {{args}}

# 运行实验：just run all | just run 26-12-02 [--plot ...]
# 实际执行的是 <date>/justfile 里的 run
run target *args:
    #!/usr/bin/env bash
    set -euo pipefail
    shopt -s nullglob
    if [[ "{{target}}" == "all" ]]; then
        dirs=([0-9][0-9]-[0-9][0-9]-[0-9][0-9]*)
        [[ ${#dirs[@]} -gt 0 ]] || { echo "no experiment directory" >&2; exit 1; }
        for d in "${dirs[@]}"; do
            echo "== run $d"
            just -f "$d/justfile" run {{args}}
        done
    else
        [[ -f "{{target}}/justfile" ]] || { echo "no such experiment: {{target}}" >&2; exit 1; }
        just -f "{{target}}/justfile" run {{args}}
    fi

# 清理单个实验的生成物：just clean 26-12-02
clean target:
    @[[ -f {{target}}/justfile ]] || { echo "no such experiment: {{target}}" >&2; exit 1; }
    @just -f {{target}}/justfile clean

# 清理全部实验的生成物 + 顶层生成物与缓存（results/、common/figures/ 也可安全再生成）
clean-all:
    #!/usr/bin/env bash
    set -euo pipefail
    shopt -s nullglob
    for d in [0-9][0-9]-[0-9][0-9]-[0-9][0-9]*; do
        echo "== clean $d"
        just -f "$d/justfile" clean
    done
    rm -rf __pycache__ .ruff_cache .pytest_cache results common/figures
    find . -name '*.pyc' -not -path './.venv/*' -not -path './.direnv/*' -delete
    echo "cleaned top-level artifacts and caches"
# 调用子目录里的任意 recipe：just do 26-12-24_sigproc_analysis plot
# （run/clean 已有同名配方；plot、paper 等只在此形式下可用）
do target recipe *args:
    @[[ -f {{target}}/justfile ]] || { echo "no such experiment: {{target}}" >&2; exit 1; }
    just -f {{target}}/justfile {{recipe}} {{args}}
