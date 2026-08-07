#!/bin/bash
# ============================================================
# SCC SOM 本地上传脚本（在 Mac 上运行，双击或 bash 执行）
# 功能: 打 tar 包 → scp 到服务器 /opt/som/ → 远程执行安装脚本
# 依赖: 服务器私钥 ~/.ssh/aliyun_deploy
# ============================================================
cd "$(dirname "$0")/.."

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
SERVER="root@39.106.67.244"
PORT="2222"
KEY="$HOME/.ssh/aliyun_deploy"

echo -e "${YELLOW}=== SCC SOM 部署上传 ===${NC}"

# ---------- 1. 检查私钥 ----------
if [ ! -f "$KEY" ]; then
  echo -e "${RED}✗ 未找到私钥 $KEY${NC}"
  echo "请确认 ~/.ssh/aliyun_deploy 存在（部署指南提到的密钥）"
  exit 1
fi

# ---------- 2. 打包项目（排除依赖/构建产物/敏感文件） ----------
echo -e "${YELLOW}[1/4] 打包项目...${NC}"
TARBALL="/tmp/som-deploy-$(date +%Y%m%d%H%M).tar.gz"
tar --exclude='frontend/node_modules' \
    --exclude='frontend/dist' \
    --exclude='backend/venv' \
    --exclude='backend/.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.db' \
    --exclude='.env' \
    --exclude='.git' \
    --exclude='logs' \
    --exclude='.DS_Store' \
    -czf "$TARBALL" backend frontend deploy 原始数据 需求说明.md 演示版.html 使用说明书.html 一键推送.command 2>/dev/null
echo "✓ 打包完成: $TARBALL ($(du -h "$TARBALL" | cut -f1))"

# ---------- 3. 上传到服务器 ----------
echo -e "${YELLOW}[2/4] 上传到 $SERVER...${NC}"
ssh -i "$KEY" -p "$PORT" "$SERVER" "mkdir -p /opt/som" 2>&1
scp -i "$KEY" -P "$PORT" "$TARBALL" "$SERVER:/opt/som/" 2>&1
echo "✓ 上传完成"

# ---------- 4. 远程解压 + 准备 .env + 执行安装 ----------
echo -e "${YELLOW}[3/4] 远程解压...${NC}"
ssh -i "$KEY" -p "$PORT" "$SERVER" "cd /opt/som && tar -xzf $TARBALL --strip-components=0 2>/dev/null || tar -xzf $TARBALL" 2>&1
# 首次部署生成 .env 模板
ssh -i "$KEY" -p "$PORT" "$SERVER" "cd /opt/som && if [ ! -f .env ]; then cp deploy/prod/.env.example .env; echo '已生成 .env 模板，请编辑填写真实密码'; fi" 2>&1

echo -e "${YELLOW}[4/4] 执行安装脚本（约 3-8 分钟）...${NC}"
echo -e "${GREEN}注意：首次部署请先编辑 /opt/som/.env 填写 MySQL 密码，然后运行:${NC}"
echo -e "${GREEN}  ssh -i ~/.ssh/aliyun_deploy -p 2222 root@39.106.67.244 \"bash /opt/som/server-install.sh\"${NC}"
echo ""
echo "如果想现在直接自动装（用随机密码，脚本会写回 .env），执行:"
echo "  ssh -i ~/.ssh/aliyun_deploy -p 2222 root@39.106.67.244 \"cd /opt/som && chmod +x server-install.sh && bash server-install.sh\""

rm -f "$TARBALL"
echo -e "${GREEN}=== 上传完成 ===${NC}"
