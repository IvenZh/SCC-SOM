#!/bin/bash
# ============================================================
# SCC SOM 一键更新前端（Mac 双击运行）
# 把本地 frontend 打包 → 上传服务器 → 服务器重建 → 生效
# 后续改完前端代码，双击本文件即可完成更新
# ============================================================
cd "$(dirname "$0")/.."

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
SERVER="root@39.106.67.244"
PORT="2222"
KEY="$HOME/.ssh/aliyun_deploy"

echo -e "${YELLOW}=== SCC SOM 前端一键更新 ===${NC}"

# 检查密钥
if [ ! -f "$KEY" ]; then
  echo -e "${RED}✗ 未找到私钥 $KEY${NC}"
  read -p "按回车退出..." _
  exit 1
fi

# 打包前端
echo -e "${GREEN}[1/3] 打包前端...${NC}"
TARBALL="/tmp/som-fe-update-$(date +%Y%m%d%H%M).tar.gz"
tar --exclude='node_modules' --exclude='dist' --exclude='.DS_Store' -czf "$TARBALL" frontend 2>/dev/null
echo "✓ 打包完成 ($(du -h "$TARBALL" | cut -f1))"

# 上传
echo -e "${GREEN}[2/3] 上传到服务器...${NC}"
scp -i "$KEY" -P "$PORT" "$TARBALL" "$SERVER:/opt/som/" 2>&1
echo "✓ 上传完成"

# 服务器重建
echo -e "${GREEN}[3/3] 服务器重建前端（约 1-2 分钟）...${NC}"
ssh -i "$KEY" -p "$PORT" "$SERVER" "cd /opt/som && rm -rf frontend && tar -xzf $(basename $TARBALL) && rm -f $(basename $TARBALL) && cd frontend && npm install --no-audit --no-fund --loglevel=error && npm run build" 2>&1

rm -f "$TARBALL"
echo ""
echo -e "${GREEN}✅ 前端更新完成！${NC}"
echo -e "浏览器无痕窗口打开: ${GREEN}http://som.sccprd.top${NC}"
read -p "按回车关闭..." _
