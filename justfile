# MEC 统一入口。全项目共用一个虚拟环境（仓库根 .venv/），依赖在仓库根 pyproject.toml。
# recipe 基于当前目录，不接收路径参数；补全已在 devShell 里注册。
set shell := ["bash", "-euo", "pipefail", "-c"]

# 列出所有 recipe
default:
    @just --list

# 新建实验日期目录（省略 date 则用今天，格式 yy-mm-dd）
new date=`date +%y-%m-%d`:
    mkdir -p {{date}}/{raw,code-draft/output,code-final/output,docs}
    cp 26-12-02/.gitignore {{date}}/.gitignore
    chmod a-w {{date}}/raw/* 2>/dev/null || true
    @echo "created {{date}}/"

# 同步仓库根的公共同虚拟环境（任意目录可执行，额外参数透传给 uv）
# 例：just sync --upgrade
sync *args:
    cd {{justfile_directory()}} && uv sync {{args}}

# 在当前代码目录运行入口 main.py，参数原样透传（共享根 .venv）
# 例：cd 26-12-02/code-draft && just run --plot
run *args:
    cd {{invocation_directory()}} && uv run --project {{justfile_directory()}} python main.py {{args}}

# 在当前目录执行一次性 python 代码
# 例：just py 'import numpy; print(numpy.__version__)'
py code:
    cd {{invocation_directory()}} && uv run --project {{justfile_directory()}} python -c {{quote(code)}}

# 清掉当前代码目录的生成物与缓存（不动共享 .venv）
clean:
    cd {{invocation_directory()}} && rm -rf output __pycache__ .ruff_cache && echo "cleaned $(pwd)"

# 提交前体检：工作区状态 + 被忽略文件 + 路径 ASCII
audit:
    @git status --short
    @echo "--- ignored ---"
    @git status --short --ignored | grep '^!!' || true
    @echo "--- non-ascii paths ---"
    @! git ls-files | LC_ALL=C grep -P '[^\x00-\x7F]' || echo "ok"