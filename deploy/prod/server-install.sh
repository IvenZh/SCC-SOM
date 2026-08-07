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
apt-get update -y
apt-get install -y python3 python3-venv python3-pip nodejs npm nginx docker.io docker-compose openssl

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
python3 -m venv venv
./venv/bin/pip install --upgrade pip -q
./venv/bin/pip install -r requirements.txt -q
echo "✓ 后端依赖完成"

# ---------- 4. 前端构建 ----------
echo -e "${YELLOW}[4/6] 构建前端...${NC}"
cd /opt/som/frontend
npm install --no-audit --no-fund --loglevel=error
npm run build
echo "✓ 前端构建完成"

# ---------- 5. systemd 服务 ----------
echo -e "${YELLOW}[5/6] 配置 systemd 服务...${NC}"
# 后端服务文件（替换端口）
sed "s/\${BACKEND_PORT}/${BACKEND_PORT:-8012}/g" /opt/som/deploy/prod/som-backend.service > /etc/systemd/system/som-backend.service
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
