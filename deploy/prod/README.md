# SCC SOM 阿里云 ECS 部署指南

按《阿里云安全部署助手_ClaudeCode部署指南》规范，使用 **systemd + gunicorn + nginx** 部署，不使用 docker-compose。

## 服务器信息

| 项目 | 值 |
|------|-----|
| IP | 39.106.67.244 |
| SSH 端口 | 2222 |
| 登录 | root + 密钥 `~/.ssh/aliyun_deploy` |
| 部署目录 | `/opt/som/` |
| 后端端口 | 8012（内网，nginx 代理） |
| 数据库 | MySQL 8.0（docker 单容器，端口 3306） |
| 公网访问 | `http://39.106.67.244` |

## 部署步骤

### 第 1 步：准备 .env（服务器上）

上传代码后，首次部署需配置环境变量：

```bash
ssh -i ~/.ssh/aliyun_deploy -p 2222 root@39.106.67.244
cd /opt/som
cp deploy/prod/.env.example .env
vim .env   # 修改 MYSQL_ROOT_PASSWORD / MYSQL_PASSWORD / SECRET_KEY
```

> 也可以不手动填，直接跑 `server-install.sh`，脚本会自动生成随机密码并写回 .env。

### 第 2 步：一键部署（服务器上）

```bash
cd /opt/som && bash server-install.sh
```

脚本自动完成：
1. 安装系统依赖（python3 / nodejs / nginx / docker）
2. 启动 MySQL 8.0 容器（若未运行）并等待就绪
3. 创建后端 venv + 安装 Python 依赖
4. npm install + 构建前端（输出到 `frontend/dist`）
5. 配置 systemd 服务 `som-backend.service`（gunicorn 监听 127.0.0.1:8012）
6. 配置 nginx 站点 `som.conf`（80 端口 → 前端静态文件 + `/api/` → 后端）

### 第 3 步：验证

```bash
# 服务状态
systemctl status som-backend
# 后端健康检查
curl http://127.0.0.1:8012/api/health
# 公网访问
curl -I http://39.106.67.244
```

浏览器打开 `http://39.106.67.244`，登录演示账号（密码 123456）：
`planner_zz` / `director_zz` / `manager` / `admin`

## 文件清单（deploy/prod/）

| 文件 | 用途 |
|------|------|
| `.env.example` | 环境变量模板（复制为 `/opt/som/.env`） |
| `som-backend.service` | systemd 服务文件（→ /etc/systemd/system/） |
| `nginx-som.conf` | nginx 站点配置（→ /etc/nginx/sites-enabled/） |
| `server-install.sh` | 服务器端一键安装脚本 |
| `upload-to-server.command` | 本地上传脚本（Mac 双击） |

## 常用运维命令

```bash
# 查看后端日志
journalctl -u som-backend -n 50 -f
# 重启后端
systemctl restart som-backend
# MySQL 容器
docker ps | grep som-mysql
docker exec -it som-mysql mysql -uroot -p
# nginx
nginx -t && systemctl reload nginx
```

## 注意事项

- 磁盘剩余约 9G，MySQL 容器镜像约 500MB，注意空间
- 禁止修改/停止已部署的 watermark_punch 和 ringo_dashboard 服务
- 后端 8012 端口属指南规定的 8012-8080 新服务区间
- 如需加域名/HTTPS，修改 `nginx-som.conf` 的 server_name 并配证书
