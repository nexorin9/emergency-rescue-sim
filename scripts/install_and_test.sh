#!/bin/bash
# 急诊抢救室仿真系统 - 安装和测试脚本

set -e  # 遇到错误立即退出

echo "=========================================="
echo "急诊抢救室多维度资源联动仿真系统"
echo "安装和测试脚本"
echo "=========================================="

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo ""
echo "项目目录: $PROJECT_DIR"
echo ""

# 进入项目目录
cd "$PROJECT_DIR"

# 检查 Python 版本
echo "[1/4] 检查 Python 版本..."
python --version || { echo "错误: 未找到 Python"; exit 1; }

# 创建虚拟环境（如果不存在）
if [ ! -d "venv" ]; then
    echo "[2/4] 创建虚拟环境..."
    python -m venv venv
fi

# 激活虚拟环境
echo "[2/4] 激活虚拟环境..."
source venv/bin/activate

# 升级 pip
echo "[2/4] 升级 pip..."
pip install --upgrade pip

# 安装依赖
echo "[3/4] 安装依赖..."
pip install -r requirements.txt
pip install -e .  # 以开发模式安装（设置 entry point）

# 运行测试
echo "[4/4] 运行测试..."
echo ""

# 运行 pytest
echo "运行单元测试..."
pytest tests/ -v

echo ""
echo "=========================================="
echo "安装和测试完成!"
echo "=========================================="
echo ""
echo "使用方法:"
echo "  python -m emergency_rescue_sim --help"
echo "  emergency-rescue-sim --help"
echo "  streamlit run src/emergency_rescue_sim/dashboard.py"
echo ""
