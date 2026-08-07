#!/bin/bash
# ============================================================
# SCC SOM 一键部署脚本（Mac 上双击运行）
# 功能: 打包 → 生成 .env → 上传 → 远程自动安装 → 验证
# 全程自动，无需手动编辑 .env（密码自动生成并本地保存）
# ============================================================
cd "$(dirname "$0")/.."

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
SERVER="root@39.106.67.244"
PORT="2222"
KEY="$HOME/.ssh/aliyun_deploy"

echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}  SCC SOM 一键部署到阿里云 ECS${NC}"
echo -e "${YELLOW}========================================${NC}"

# ---------- 1. 检查私钥 ----------
if [ ! -f "$KEY" ]; then
  echo -e "${RED}✗ 未找到私钥 $KEY${NC}"
  echo "请确认 ~/.ssh/aliyun_deploy 存在（部署指南里的密钥）"
  read -p "按回车退出..." _
  exit 1
fi
echo -e "✓ 私钥就绪"

# ---------- 2. 检查服务器连通性 ----------
echo -e "${YELLOW}[1/6] 测试服务器连接...${NC}"
if ! ssh -i "$KEY" -p "$PORT" -o ConnectTimeout=10 "$SERVER" "echo connected" 2>&1 | grep -q connected; then
  echo -e "${RED}✗ 无法连接服务器，请检查：${NC}"
  echo "  - 私钥 ~/.ssh/aliyun_deploy 是否有效"
  echo "  - 服务器 39.106.67.244 端口 2222 是否可达"
  read -p "按回车退出..." _
  exit 1
fi
echo -e "✓ 服务器连接正常"

# ---------- 3. 生成 .env（若不存在） ----------
echo -e "${YELLOW}[2/6] 准备 .env...${NC}"
if [ -f deploy/prod/.env ]; then
  echo "使用现有 .env"
  cp deploy/prod/.env /tmp/som-env-tmp
else
  echo "生成新的 .env（自动生成随机密码）..."
  cp deploy/prod/.env.example /tmp/som-env-tmp
  # 生成随机密码
  ROOT_PWD=$(openssl rand -hex 12)
  DB_PWD=$(openssl rand -hex 12)
  SECRET=$(openssl rand -hex 32)
  sed -i.bak "s/^MYSQL_ROOT_PASSWORD=.*/MYSQL_ROOT_PASSWORD=$ROOT_PWD/" /tmp/som-env-tmp
  sed -i.bak "s/^MYSQL_PASSWORD=.*/MYSQL_PASSWORD=$DB_PWD/" /tmp/som-env-tmp
  sed -i.bak "s/^SECRET_KEY=.*/SECRET_KEY=$SECRET/" /tmp/som-env-tmp
  # 同步替换 DATABASE_URL 中的占位密码
  sed -i.bak "s|DATABASE_URL=mysql+pymysql://som_user:CHANGE_ME_DB_PWD@|DATABASE_URL=mysql+pymysql://som_user:$DB_PWD@|" /tmp/som-env-tmp
  rm -f /tmp/som-env-tmp.bak
  echo -e "✓ 已生成 .env，密码已保存到本地 deploy/prod/.env"
  cp /tmp/som-env-tmp deploy/prod/.env
fi

# ---------- 4. 打包 ----------
echo -e "${YELLOW}[3/6] 打包项目...${NC}"
TARBALL="/tmp/som-deploy-$(date +%Y%m%d%H%M).tar.gz"
tar --exclude='frontend/node_modules' \
    --exclude='frontend/dist' \
    --exclude='backend/venv' \
    --exclude='backend/.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.db' \
    --exclude='.git' \
    --exclude='logs' \
    --exclude='.DS_Store' \
    -czf "$TARBALL" backend frontend deploy 原始数据 需求说明.md 2>/dev/null
echo "✓ 打包完成: $(du -h "$TARBALL" | cut -f1)"

# ---------- 5. 上传 .env + 代码包 ----------
echo -e "${YELLOW}[4/6] 上传到服务器...${NC}"
ssh -i "$KEY" -p "$PORT" "$SERVER" "mkdir -p /opt/som" 2>&1
scp -i "$KEY" -P "$PORT" /tmp/som-env-tmp "$SERVER:/opt/som/.env" 2>&1
scp -i "$KEY" -P "$PORT" "$TARBALL" "$SERVER:/opt/som/" 2>&1
echo -e "✓ 上传完成"

# ---------- 6. 远程解压 + 执行安装 ----------
echo -e "${YELLOW}[5/6] 远程解压并安装（约 3-8 分钟）...${NC}"
ssh -i "$KEY" -p "$PORT" "$SERVER" "cd /opt/som && tar -xzf $(basename $TARBALL) && rm -f $(basename $TARBALL) && chmod +x deploy/prod/server-install.sh" 2>&1
echo -e "开始执行安装脚本..."
ssh -i "$KEY" -p "$PORT" "$SERVER" "cd /opt/som && bash deploy/prod/server-install.sh" 2>&1

# ---------- 7. 验证 ----------
echo -e "${YELLOW}[6/6] 验证部署...${NC}"
echo "后端健康检查:"
curl -s -m 10 "http://39.106.67.244/api/health" 2>&1 || ssh -i "$KEY" -p "$PORT" "$SERVER" "curl -s http://127.0.0.1:8012/api/health" 2>&1
echo ""
echo "前端页面:"
curl -s -o /dev/null -w "HTTP %{http_code}\n" -m 10 "http://39.106.67.244" 2>&1 || echo "（公网 curl 不可用，请用浏览器访问 http://39.106.67.244 确认）"

rm -f "$TARBALL" /tmp/som-env-tmp
echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ 部署完成！${NC}"
echo -e "访问: ${GREEN}http://som.sccprd.top${NC}（或 http://39.106.67.244）"
echo -e "演示账号: planner_zz / director_zz / manager / admin（密码 123456）"
echo -e "数据库密码已保存: ${YELLOW}deploy/prod/.env${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "提示: 如果无法用域名访问，请确认 som.sccprd.top 已解析到 39.106.67.244"
echo "  - 域名服务商后台已添加 A 记录: 主机记录 som → 39.106.67.244"
read -p "按回车关闭..." _
