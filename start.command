#!/bin/bash
# ============================================================
# SOM 排班 & 加班管理系统 - 一键启动（macOS / Linux）
#
# 方式1：双击本文件（若被系统拦截，见文件顶部说明）
# 方式2：在终端执行  bash start.command
# 方式3：手动分步启动（见 README.md）
#
# 日志文件：logs/backend.log  logs/frontend.log
# 退出：按 Ctrl+C
# ============================================================

cd "$(dirname "$0")"
mkdir -p logs

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${YELLOW}=== SOM 排班 & 加班管理系统 启动中 ===${NC}"
echo -e "工作目录: $(pwd)"

# ---------- 前置检查 ----------
if ! command -v python3 >/dev/null 2>&1; then
  echo -e "${RED}✗ 未找到 python3${NC}"
  echo "请安装 Python 3.10+ : https://www.python.org/downloads/"
  read -p "按回车退出..." _
  exit 1
fi
if ! command -v node >/dev/null 2>&1; then
  echo -e "${RED}✗ 未找到 node${NC}"
  echo "请安装 Node.js 18+ : https://nodejs.org/"
  read -p "按回车退出..." _
  exit 1
fi
echo -e "✓ python3: $(python3 --version)   node: $(node --version)"

# ---------- 1. 后端 ----------
echo -e "\n${GREEN}[1/3] 启动后端 (FastAPI :8000)${NC}"
if [ ! -d backend/.venv ]; then
  echo "首次运行，创建后端虚拟环境并安装依赖（可能需要几分钟）..."
  python3 -m venv backend/.venv || { echo -e "${RED}✗ 创建虚拟环境失败${NC}"; exit 1; }
  backend/.venv/bin/pip install --upgrade pip -q
  backend/.venv/bin/pip install -r backend/requirements.txt \
    || { echo -e "${RED}✗ 后端依赖安装失败，见 logs/backend_install.log${NC}"; exit 1; }
  echo -e "✓ 后端依赖安装完成"
fi
cd backend
nohup .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 > ../logs/backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# 等待后端就绪
for i in $(seq 1 20); do
  if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
    echo -e "✓ 后端已就绪 (PID $BACKEND_PID)"
    break
  fi
  if [ $i -eq 20 ]; then
    echo -e "${RED}✗ 后端启动失败，查看日志:${NC}"
    echo "  cat logs/backend.log"
    read -p "按回车退出..." _
    exit 1
  fi
  sleep 1
done

# ---------- 2. 前端 ----------
echo -e "\n${GREEN}[2/3] 启动前端 (Vue3 :5173)${NC}"
cd frontend
if [ ! -d node_modules ]; then
  echo "首次运行，安装前端依赖（可能需要几分钟）..."
  npm install --no-audit --no-fund \
    || { echo -e "${RED}✗ 前端依赖安装失败，见 logs/frontend_install.log${NC}"; exit 1; }
  echo -e "✓ 前端依赖安装完成"
fi
nohup npm run dev > ../logs/frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

# 等待前端就绪
for i in $(seq 1 20); do
  if curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/ 2>/dev/null | grep -q 200; then
    echo -e "✓ 前端已就绪 (PID $FRONTEND_PID)"
    break
  fi
  if [ $i -eq 20 ]; then
    echo -e "${RED}✗ 前端启动失败，查看日志:${NC}"
    echo "  cat logs/frontend.log"
    read -p "按回车退出..." _
    exit 1
  fi
  sleep 1
done

# ---------- 3. 打开浏览器 ----------
echo -e "\n${GREEN}[3/3] 打开浏览器${NC}"
URL="http://localhost:5173"
echo -e "系统已启动，访问: ${YELLOW}${URL}${NC}"
echo -e "演示账号（密码均 123456）：${YELLOW}planner_zz / director_zz / manager / admin${NC}"
open "$URL" 2>/dev/null || xdg-open "$URL" 2>/dev/null || echo "请手动在浏览器打开 $URL"

echo -e "\n${YELLOW}服务运行中，按 Ctrl+C 停止。日志: logs/backend.log logs/frontend.log${NC}"
trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo -e "${RED}已停止全部服务${NC}"; exit 0' INT TERM
wait
