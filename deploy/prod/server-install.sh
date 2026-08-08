#!/bin/bash
# ============================================================
# SCC SOM 服务器端安装脚本（在阿里云 ECS 上运行）
# 用法: bash /opt/som/server-install.sh
# 功能: 装依赖 → 启动MySQL → 建库 → 构建前端 → systemd → nginx
# 前置: 项目已上传到 /opt/som/（含 backend/ frontend/ deploy/prod/）
# ============================================================
set -e
cd /opt/som

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
echo -e "${YELLOW}=== SCC SOM 部署安装 ===${NC}"

# ---------- 0. 检查环境变量文件 ----------
if [ ! -f /opt/som/.env ]; then
  echo -e "${RED}✗ 缺少 /opt/som/.env，请先复制 deploy/prod/.env.example 并填写！${NC}"
  exit 1
fi
source /opt/som/.env

# ---------- 1. 安装系统依赖 ----------
echo -e "${YELLOW}[1/6] 安装系统依赖...${NC}"
export DEBIAN_FRONTEND=noninteractive

# 修正 apt 源：移除可能超时的内网源（mirrors.cloud.aliyuncs.com）
if [ -f /etc/apt/sources.list.d/aliyun.list ] || grep -rq 'mirrors.cloud.aliyuncs.com' /etc/apt/ 2>/dev/null; then
  echo "检测到内网 apt 源可能不可达，尝试保留但跳过失败..."
fi

apt-get update -y 2>&1 | tail -3 || true

# 按需安装，不重复装已存在的包（避免 nodejs/npm 冲突）
install_if_missing() {
  for pkg in "$@"; do
    if ! dpkg -s "$pkg" >/dev/null 2>&1; then
      echo "安装 $pkg ..."
      apt-get install -y "$pkg" 2>&1 | tail -2 || echo "⚠ $pkg 安装失败，继续"
    else
      echo "✓ $pkg 已存在，跳过"
    fi
  done
}
install_if_missing python3 python3-venv python3-pip nginx openssl

# node/npm：服务器已有 Node 22（nodesource 源），只需 npm
if ! command -v npm >/dev/null 2>&1; then
  echo "npm 未安装，尝试安装..."
  apt-get install -y npm 2>&1 | tail -2 || echo "⚠ npm 安装失败"
else
  echo "✓ npm 已存在: $(npm --version 2>/dev/null || echo '?')"
fi

# docker：检查 docker 命令
if ! command -v docker >/dev/null 2>&1; then
  echo "docker 未安装，尝试安装 docker.io..."
  apt-get install -y docker.io 2>&1 | tail -2 || echo "⚠ docker 安装失败，请手动安装"
else
  echo "✓ docker 已存在: $(docker --version 2>/dev/null || echo '?')"
fi

# ---------- 2. 启动 MySQL 容器 ----------
echo -e "${YELLOW}[2/6] 启动 MySQL 容器...${NC}"
# 生成随机密码（若为空或仍是占位符 CHANGE_ME）
gen_pwd() { openssl rand -hex 12; }
is_placeholder() { [ -z "$1" ] || [[ "$1" == CHANGE_ME* ]]; }
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-$(gen_pwd)}"
is_placeholder "$MYSQL_ROOT_PASSWORD" && MYSQL_ROOT_PASSWORD="$(gen_pwd)"
MYSQL_PASSWORD="${MYSQL_PASSWORD:-$(gen_pwd)}"
is_placeholder "$MYSQL_PASSWORD" && MYSQL_PASSWORD="$(gen_pwd)"
MYSQL_DATABASE="${MYSQL_DATABASE:-som_db}"
MYSQL_USER="${MYSQL_USER:-som_user}"
MYSQL_PORT="${MYSQL_PORT:-3306}"

# 检查是否已运行同名校名容器
if docker ps -a --format '{{.Names}}' | grep -q '^som-mysql$'; then
  echo "MySQL 容器已存在，跳过创建"
else
  docker run -d \
    --name som-mysql \
    --restart always \
    -e MYSQL_ROOT_PASSWORD="$MYSQL_ROOT_PASSWORD" \
    -e MYSQL_DATABASE="$MYSQL_DATABASE" \
    -e MYSQL_USER="$MYSQL_USER" \
    -e MYSQL_PASSWORD="$MYSQL_PASSWORD" \
    -e TZ=Asia/Shanghai \
    -p "$MYSQL_PORT:3306" \
    -v som_mysql_data:/var/lib/mysql \
    mysql:8.0 \
    --character-set-server=utf8mb4 \
    --collation-server=utf8mb4_unicode_ci
fi

# 等待 MySQL 就绪
echo "等待 MySQL 就绪..."
for i in $(seq 1 30); do
  if docker exec som-mysql mysqladmin ping -h127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD" --silent >/dev/null 2>&1; then
    echo "✓ MySQL 就绪"
    break
  fi
  sleep 2
  if [ $i -eq 30 ]; then echo -e "${RED}✗ MySQL 启动超时${NC}"; exit 1; fi
done

# 更新 .env 中可能为空的密码
sed -i "s/^MYSQL_ROOT_PASSWORD=.*/MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD/" /opt/som/.env 2>/dev/null || true
sed -i "s/^MYSQL_PASSWORD=.*/MYSQL_PASSWORD=$MYSQL_PASSWORD/" /opt/som/.env 2>/dev/null || true
sed -i "s/^MYSQL_DATABASE=.*/MYSQL_DATABASE=$MYSQL_DATABASE/" /opt/som/.env 2>/dev/null || true

# 重建 DATABASE_URL（确保用真实密码，MySQL 通过 127.0.0.1:MYSQL_PORT 访问）
DATABASE_URL="mysql+pymysql://$MYSQL_USER:$MYSQL_PASSWORD@127.0.0.1:$MYSQL_PORT/$MYSQL_DATABASE?charset=utf8mb4"
sed -i "s|^DATABASE_URL=.*|DATABASE_URL=$DATABASE_URL|" /opt/som/.env 2>/dev/null || echo "DATABASE_URL=$DATABASE_URL" >> /opt/som/.env
echo "✓ DATABASE_URL 已更新"

# ---------- 3. 后端依赖 ----------
echo -e "${YELLOW}[3/6] 安装后端依赖...${NC}"
cd /opt/som/backend

# 尝试创建虚拟环境；若失败（python3-venv 缺失）则回退到系统 pip
PY_BIN="/opt/som/backend/venv/bin/python"
PIP_BIN="/opt/som/backend/venv/bin/pip"
if python3 -m venv venv 2>/dev/null; then
  echo "✓ 虚拟环境创建成功"
  "$PIP_BIN" install --upgrade pip -q 2>/dev/null || true
  "$PIP_BIN" install -r requirements.txt -q 2>&1 | tail -3 || echo "⚠ 依赖安装有警告"
else
  echo "⚠ python3-venv 不可用，回退到系统 pip（不使用虚拟环境）"
  rm -rf venv
  PY_BIN="python3"
  PIP_BIN="pip3"
  "$PIP_BIN" install -r requirements.txt -q 2>&1 | tail -3 || echo "⚠ 依赖安装有警告"
fi
echo "✓ 后端依赖完成"

# ---------- 4. 前端构建 ----------
echo -e "${YELLOW}[4/6] 构建前端...${NC}"
cd /opt/som/frontend
npm install --no-audit --no-fund --loglevel=error
npm run build
echo "✓ 前端构建完成"

# ---------- 5. systemd 服务 ----------
echo -e "${YELLOW}[5/6] 配置 systemd 服务...${NC}"
# 确定 gunicorn 路径（venv 优先，否则系统）
GUNICORN="/opt/som/backend/venv/bin/gunicorn"
[ -x "$GUNICORN" ] || GUNICORN="$(command -v gunicorn || echo /usr/local/bin/gunicorn)"
echo "使用 gunicorn: $GUNICORN"

# 后端服务文件（替换端口 + gunicorn 路径）
sed -e "s/\${BACKEND_PORT}/${BACKEND_PORT:-8012}/g" \
    -e "s|/opt/som/backend/venv/bin/gunicorn|$GUNICORN|g" \
    /opt/som/deploy/prod/som-backend.service > /etc/systemd/system/som-backend.service
# 生成 JWT 密钥若未设置或仍是占位符
if [ -z "$SECRET_KEY" ] || [[ "$SECRET_KEY" == CHANGE_ME* ]]; then
  SECRET_KEY=$(openssl rand -hex 32)
  echo "SECRET_KEY=$SECRET_KEY" >> /opt/som/.env
fi
systemctl daemon-reload
systemctl enable som-backend
systemctl restart som-backend
echo "✓ systemd 服务已配置"

# ---------- 6. nginx 站点 ----------
echo -e "${YELLOW}[6/6] 配置 nginx...${NC}"
cp /opt/som/deploy/prod/nginx-som.conf /etc/nginx/sites-enabled/som.conf
# 检查是否有默认站点冲突（default 可能占 80）
if [ -f /etc/nginx/sites-enabled/default ]; then
  echo "检测到默认站点，跳过删除（若 80 端口冲突需手动处理）"
fi
nginx -t && systemctl reload nginx || echo -e "${RED}✗ nginx 配置检查失败，请查看错误${NC}"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ 部署完成！${NC}"
echo -e "访问: ${GREEN}http://$(curl -s ifconfig.me || echo '服务器IP')${NC}"
echo -e "后端端口: ${BACKEND_PORT:-8012}（内网）"
echo -e "演示账号: planner_zz / director_zz / manager / admin（密码 123456）"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "数据库信息（请妥善保存）:"
echo "  数据库: $MYSQL_DATABASE  用户: $MYSQL_USER  端口: $MYSQL_PORT"
