# MEC 实验仓库统一入口
#
# 约定：所有简单脚本行为（建骨架、装依赖、跑 python、传参、清理、检查 ignore）
# 一律走 just，不要在终端里手敲长命令。完整实验的复现命令写进
# <yy-mm-dd>/docs/README.md「复现」段，形式就是一条 `just` 调用。

set shell := ["bash", "-euo", "pipefail", "-c"]

# 日期目录名，供 recipes 校验/引用
date_pattern := "[0-9][0-9]-[0-9][0-9]-[0-9][0-9]"

# 默认行为：列出所有 recipes
default:
    @just --list

# 列出所有实验日期目录
list:
    @ls -d {{date_pattern}} 2>/dev/null || echo "(no experiment yet)"

# 新建日期目录骨架（date 省略时取系统日期）
new date=`date +%y-%m-%d`:
    mkdir -p {{date}}/{raw,code-draft/output,code-final/output,docs}
    cp 26-12-02/.gitignore {{date}}/.gitignore
    chmod a-w {{date}}/raw/* 2>/dev/null || true
    @echo "created {{date}}/ -> fill docs/README.md and INDEX.md next"

# 同步某目录的 uv 环境（dir 形如 26-12-02/code-draft）
sync dir:
    cd {{dir}} && uv sync

# 在指定目录里运行 python 脚本，其余参数原样透传
# 例：just run 26-12-02/code-draft fit_magnet.py --data ../raw/raw_data.toml --plot
run dir script *args:
    cd {{dir}} && uv run python {{script}} {{args}}

# 直接执行 python 代码片段（不经文件）；code 整体作为单个参数传入
# 例：just py 26-12-02/code-draft 'import numpy; print(numpy.__version__)'
py dir code:
    cd {{dir}} && uv run python -c {{quote(code)}}

# 校验路径是否会被 git 跟踪（白名单下"静默丢失"的唯一可靠检查）
check path:
    git check-ignore -v {{path}} || echo "TRACKED: {{path}}"

# 清掉某日期目录的生成物与虚拟环境（只删 output/ 与 .venv/）
clean date:
    rm -rf {{date}}/code-draft/output {{date}}/code-final/output
    rm -rf {{date}}/code-draft/.venv {{date}}/code-final/.venv
    @echo "cleaned generated artifacts of {{date}}/"

# 提交前体检：状态 + 被忽略的文件 + 全仓路径 ASCII 检查
audit:
    @git status --short
    @echo "--- ignored (should be outputs/venv only) ---"
    @git status --short --ignored | grep '^!!' || true
    @echo "--- non-ascii paths (must be empty) ---"
    @! git ls-files | LC_ALL=C grep -P '[^\x00-\x7F]' || echo "ok"