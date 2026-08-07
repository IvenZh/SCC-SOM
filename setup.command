#!/bin/bash
# ============================================================
# SOM - 一键安装依赖（首次运行先双击这个）
# 在你的 Mac 上安装 Python venv 和 Node 依赖
# ============================================================
cd "$(dirname "$0")"
mkdir -p logs

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${YELLOW}=== SOM 依赖安装 ===${NC}"
echo -e "目录: $(pwd)"
echo ""

# ---------- 环境检查 ----------
if ! command -v python3 >/dev/null 2>&1; then
  echo -e "${RED}✗ 未找到 python3，请安装: https://www.python.org/downloads/${NC}"
  read -p "按回车退出..." _
  exit 1
fi
if ! command -v node >/dev/null 2>&1; then
  echo -e "${RED}✗ 未找到 node，请安装: https://nodejs.org/${NC}"
  read -p "按回车退出..." _
  exit 1
fi
echo -e "✓ python3: $(python3 --version)"
echo -e "✓ node:    $(node --version)"

# ---------- 后端依赖 ----------
echo -e "\n${GREEN}[1/2] 安装后端依赖 (Python venv)${NC}"
if [ ! -d backend/.venv ]; then
  echo "创建虚拟环境 backend/.venv ..."
  python3 -m venv backend/.venv
fi
echo "安装 pip 依赖（几分钟，请耐心等待）..."
backend/.venv/bin/pip install --upgrade pip -q
backend/.venv/bin/pip install -r backend/requirements.txt > logs/backend_install.log 2>&1
if [ $? -eq 0 ]; then
  echo -e "✓ 后端依赖安装完成"
else
  echo -e "${RED}✗ 后端依赖安装失败，日志见 logs/backend_install.log${NC}"
  read -p "按回车退出..." _
  exit 1
fi

# ---------- 前端依赖 ----------
echo -e "\n${GREEN}[2/2] 安装前端依赖 (npm)${NC}"
echo "为避免平台不兼容，先删除旧的 node_modules..."
rm -rf frontend/node_modules
cd frontend
npm install --no-audit --no-fund > ../logs/frontend_install.log 2>&1
if [ $? -eq 0 ]; then
  echo -e "✓ 前端依赖安装完成"
else
  echo -e "${RED}✗ 前端依赖安装失败，日志见 logs/frontend_install.log${NC}"
  read -p "按回车退出..." _
  exit 1
fi
cd ..

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ 依赖安装全部完成！${NC}"
echo -e "接下来双击 ${YELLOW}start.command${NC} 启动系统"
echo -e "${GREEN}========================================${NC}"
read -p "按回车关闭本窗口..." _
