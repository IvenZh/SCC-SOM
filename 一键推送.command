#!/bin/bash
# ============================================================
# SOM 排班 & 加班管理系统 - 一键推送 GitHub
# 双击运行本文件，或在终端执行: bash 一键推送.command
# 自动完成：安全检查 → git add/commit → 版本号 → CHANGELOG → push
# ============================================================
cd "$(dirname "$0")"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
REMOTE="https://github.com/IvenZh/SCC-SOM.git"

echo -e "${YELLOW}=== SCC SOM 一键推送 GitHub ===${NC}"

# ---------- 1. 检查远程仓库 ----------
if ! git remote | grep -q origin; then
  echo -e "${GREEN}添加远程仓库: $REMOTE${NC}"
  git remote add origin "$REMOTE"
fi
echo -e "✓ 远程仓库: $(git remote get-url origin)"

# ---------- 2. 安全检查 ----------
echo -e "${YELLOW}[1/5] 安全检查...${NC}"
BAD=$(git ls-files | grep -E '(\.env$|\.pem$|\.key$|id_rsa|credentials|token)' | grep -v '\.example' || true)
if [ -n "$BAD" ]; then
  echo -e "${RED}✗ 检测到敏感文件，已中止:${NC}"
  echo "$BAD"
  read -p "按回车退出..." _
  exit 1
fi
echo -e "✓ 无敏感文件"

# ---------- 3. 检查改动 ----------
echo -e "${YELLOW}[2/5] 检查改动...${NC}"
if [ -z "$(git status --porcelain)" ]; then
  echo -e "${YELLOW}没有改动，检查是否有未推送的提交...${NC}"
  if [ -z "$(git log origin/main..main 2>/dev/null || git log main 2>/dev/null)" ]; then
    echo -e "✓ 所有内容已推送"
  else
    echo -e "${GREEN}有未推送提交，直接推送...${NC}"
  fi
else
  # 推断 commit 类型
  CHANGED=$(git status --porcelain | head -20)
  echo "改动文件:"
  echo "$CHANGED" | head -20
  echo ""
  read -p "提交类型 (feat/fix/docs/test): " TYPE
  TYPE=${TYPE:-feat}
  read -p "提交描述: " DESC
  echo -e "${YELLOW}[3/5] git add + commit...${NC}"
  git add -A
  git commit -m "$TYPE: $DESC"
fi

# ---------- 4. 版本号 + CHANGELOG ----------
echo -e "${YELLOW}[4/5] 计算版本号...${NC}"
LAST=$(git tag -l 'v*' | sort -V | tail -1)
# 判断本次是否有新提交（改动过或已有未推送提交）
HAS_NEW=$(git log origin/main..main --oneline 2>/dev/null | wc -l | tr -d ' ')
if [ -z "$LAST" ]; then
  NEW_VER="v0.1.0"
elif [ "${HAS_NEW:-0}" -eq 0 ]; then
  # 没有新提交：直接复用现有版本号，仅推送
  NEW_VER="$LAST"
  echo -e "无新提交，复用版本: ${GREEN}$NEW_VER${NC}"
  echo -e "${YELLOW}[5/5] git push...${NC}"
  git push -u origin main
  git push origin "$NEW_VER"
  echo -e "${GREEN}✅ 推送完成！${NC}"
  echo -e "版本: $NEW_VER"
  echo -e "远程: $(git remote get-url origin)"
  read -p "按回车关闭..." _
  exit 0
else
  BASE="${LAST#v}"
  MAJOR="${BASE%%.*}"; MINOR="${BASE%.*}"; MINOR="${MINOR#*.}"; PATCH="${BASE##*.}"
  if git log -1 --pretty=%s | grep -q "BREAKING"; then
    MAJOR=$((MAJOR+1)); MINOR=0; PATCH=0
  elif git log -1 --pretty=%s | grep -qE "^feat"; then
    MINOR=$((MINOR+1)); PATCH=0
  else
    PATCH=$((PATCH+1))
  fi
  NEW_VER="v$MAJOR.$MINOR.$PATCH"
fi
echo -e "新版本: ${GREEN}$NEW_VER${NC}"
echo "## [$NEW_VER] - $(date +%F)" >> CHANGELOG.md
echo "" >> CHANGELOG.md
git log --oneline -10 | sed 's/^/- /' >> CHANGELOG.md
echo "" >> CHANGELOG.md
git add CHANGELOG.md
git commit -m "docs: 更新 CHANGELOG 到 $NEW_VER" 2>&1 | tail -1
git tag -a "$NEW_VER" -m "release $NEW_VER"

# ---------- 5. 推送 ----------
echo -e "${YELLOW}[5/5] git push...${NC}"
git push -u origin main
git push origin "$NEW_VER"

echo -e "${GREEN}✅ 推送完成！${NC}"
echo -e "版本: $NEW_VER"
echo -e "远程: $(git remote get-url origin)"
read -p "按回车关闭..." _
