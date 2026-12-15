#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# logmigrate 自动化迁移脚本
#
# 在目标项目根目录执行：
#   bash /path/to/run-migrate.sh [mode] [dir]
#
# 参数：
#   mode  运行模式，默认 all（可选：all | migrate-only | check | fix-invoker | migrate 等）
#   dir   扫描目录，默认 .
#
# 特殊模式：
#   migrate-only  只运行日志迁移管道（migrate → replace-zap-any → fix-err-deref），
#                 跳过 fix-invoker（适用于已在步骤 5 用 sed 完成 invoker 替换的场景）
#
# ⚠ 注意：fix-invoker 模式依赖 go/packages 类型分析，需要 go mod tidy 成功。
# 如果项目仍依赖 vega/invoker（传递依赖 coreos/etcd → grpc/naming），
# go mod tidy 会失败，fix-invoker 无法使用。推荐在步骤 5 中用 sed 替换 invoker，
# 然后使用 migrate-only 模式运行此脚本。
#
# 此脚本自动处理 vendor 环境下的依赖安装、工具复制、运行和清理。
# ═══════════════════════════════════════════════════════════════
set -euo pipefail

MODE="${1:-all}"
DIR="${2:-.}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TOOL_SRC="$SCRIPT_DIR/logmigrate/main.go"
TOOL_DST="cmd/logmigrate"

# 检查是否在 Go 模块根目录
if [ ! -f "go.mod" ]; then
    echo "❌ 未找到 go.mod，请在项目根目录执行"
    exit 1
fi

if [ ! -f "$TOOL_SRC" ]; then
    echo "❌ 未找到迁移工具: $TOOL_SRC"
    exit 1
fi

HAS_VENDOR=false
if [ -d "vendor" ]; then
    HAS_VENDOR=true
fi

echo "=== logmigrate 自动化 ==="
echo "模式: $MODE | 目录: $DIR | vendor: $HAS_VENDOR"
echo ""

# 1. 复制工具到项目
echo "[1/4] 复制迁移工具..."
mkdir -p "$TOOL_DST"
cp "$TOOL_SRC" "$TOOL_DST/main.go"
echo "  → $TOOL_DST/main.go"

# 2. 安装依赖（go/packages 需要 golang.org/x/tools）
echo "[2/4] 安装 golang.org/x/tools 依赖..."
GOFLAGS=-mod=mod go get golang.org/x/tools/go/packages

# go mod tidy 可能因 vega/invoker 传递依赖（coreos/etcd → grpc/naming）而失败
# 如果失败，输出警告但不中止（日志迁移不依赖 invoker 的类型分析）
if ! go mod tidy 2>/dev/null; then
    echo "  ⚠ go mod tidy 失败（可能因 vega/invoker 传递依赖问题）"
    echo "  → 如果使用 fix-invoker 模式，此步骤会导致类型分析失败"
    echo "  → 推荐：先用 sed 替换 invoker（SKILL.md 步骤 5），再使用 migrate-only 模式"
    TIDY_FAILED=true
else
    TIDY_FAILED=false
fi

if [ "$HAS_VENDOR" = true ]; then
    echo "  检测到 vendor 目录，执行 go mod vendor..."
    go mod vendor 2>/dev/null || echo "  ⚠ go mod vendor 失败，继续尝试..."
fi

# 3. 运行迁移
echo "[3/4] 运行迁移 (mode=$MODE)..."
echo ""

RESULT=0

if [ "$MODE" = "migrate-only" ]; then
    # migrate-only 模式：跳过 fix-invoker，只运行日志相关迁移
    echo "--- migrate-only 模式：跳过 fix-invoker，依次运行 migrate → replace-zap-any → fix-err-deref ---"
    echo ""

    echo "=== [1/3] migrate ==="
    go run "./$TOOL_DST" -mode=migrate -dir="$DIR" || RESULT=$?

    if [ $RESULT -eq 0 ]; then
        echo ""
        echo "=== [2/3] replace-zap-any ==="
        go run "./$TOOL_DST" -mode=replace-zap-any -dir="$DIR" || RESULT=$?
    fi

    if [ $RESULT -eq 0 ]; then
        echo ""
        echo "=== [3/3] fix-err-deref ==="
        go run "./$TOOL_DST" -mode=fix-err-deref -dir="$DIR" || RESULT=$?
    fi
elif [ "$MODE" = "fix-invoker" ] && [ "$TIDY_FAILED" = true ]; then
    echo "❌ fix-invoker 模式无法使用：go mod tidy 失败"
    echo "   原因：vega/invoker 传递依赖 coreos/etcd → grpc/naming（gRPC v1.58+ 已删除）"
    echo "   解决：在 SKILL.md 步骤 5 中使用 sed 替换 invoker，然后使用 migrate-only 模式"
    RESULT=1
else
    go run "./$TOOL_DST" -mode="$MODE" -dir="$DIR" || RESULT=$?
fi

# 4. 清理
echo ""
echo "[4/4] 清理..."
rm -rf "$TOOL_DST"

# 如果是 all 或 migrate-only 模式，额外运行 check
if { [ "$MODE" = "all" ] || [ "$MODE" = "migrate-only" ]; } && [ $RESULT -eq 0 ]; then
    echo ""
    echo "=== 运行验证 ==="
    # 重新复制运行 check
    mkdir -p "$TOOL_DST"
    cp "$TOOL_SRC" "$TOOL_DST/main.go"
    go run "./$TOOL_DST" -mode=check -dir="$DIR" || true
    rm -rf "$TOOL_DST"
fi

# 最终整理
echo ""
echo "=== 整理依赖 ==="
if go mod tidy 2>/dev/null; then
    if [ "$HAS_VENDOR" = true ]; then
        go mod vendor
    fi
else
    echo "⚠ go mod tidy 失败，跳过依赖整理（可能仍有未迁移的包引用）"
fi

# 格式化代码（goimports 优先，回退到 go fmt）
echo ""
echo "=== 格式化代码 ==="
if command -v goimports &>/dev/null; then
    echo "使用 goimports 格式化..."
    goimports -w "./$DIR"
else
    echo "goimports 未安装，使用 go fmt 格式化..."
    go fmt "./..."
fi

echo ""
if [ $RESULT -eq 0 ]; then
    echo "✓ 完成！建议执行: go build ./..."
    echo ""
    # 满屏加粗标红警告
    RED='\033[1;31m'
    NC='\033[0m'
    echo ""
    echo -e "${RED}🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨${NC}"
    echo -e "${RED}🚨                                                                      🚨${NC}"
    echo -e "${RED}🚨       ⛔  仔细再审核下代码改动，不要一把梭！！ ⛔       🚨${NC}"
    echo -e "${RED}🚨                                                                      🚨${NC}"
    echo -e "${RED}🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨🚨${NC}"
    echo ""
    echo -e "${RED}  升级完成后必须逐文件 review 所有改动！自动迁移不能保证 100% 正确！${NC}"
    echo -e "${RED}  → git diff 逐文件审核，特别关注 类型转换、nil 指针、并发安全${NC}"
    echo -e "${RED}  → 确认 zap.Any 特化、err.Error() 替换、Invoker 收敛是否正确${NC}"
    echo -e "${RED}  → 跑一遍单元测试！${NC}"
    echo ""
else
    echo "✗ 迁移过程中有错误（退出码: $RESULT）"
fi
exit $RESULT
