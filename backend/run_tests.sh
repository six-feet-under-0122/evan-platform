#!/bin/bash
# 测试运行脚本
# 用法：./run_tests.sh [选项]

set -e

cd "$(dirname "$0")" || exit

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}=== Evan 平台测试套件 ===${NC}"
echo ""

# 确定要运行的测试
TEST_PATH="${1:-.}"
PYTEST_ARGS="${2:--v --tb=short}"

# 检查虚拟环境
if [ -z "$VIRTUAL_ENV" ]; then
    echo -e "${YELLOW}虚拟环境未激活，尝试激活...${NC}"
    if [ -d ".venv" ]; then
        source .venv/bin/activate
    elif [ -d "venv" ]; then
        source venv/bin/activate
    else
        echo "找不到虚拟环境"
        exit 1
    fi
fi

# 检查依赖
echo -e "${YELLOW}检查依赖...${NC}"
pip install pytest pytest-cov 2>/dev/null || true

echo -e "${GREEN}✓ 准备完成${NC}"
echo ""

# 运行测试
echo -e "${YELLOW}运行测试: $TEST_PATH${NC}"
python -m pytest "$TEST_PATH" $PYTEST_ARGS

echo ""
echo -e "${GREEN}✓ 测试完成${NC}"
