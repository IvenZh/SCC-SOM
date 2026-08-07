# SOM 排班 & 加班管理系统

Samson 公司生产部的排班 & 加班管理小程序。

## 技术栈

- 后端：Python FastAPI + SQLAlchemy（开发 SQLite / 生产 MySQL8.0）
- 前端：Vue3 + Vite + NaiveUI（PC/移动端适配）
- 报表：openpyxl
- 部署：docker-compose（阿里云 ECS）

## 目录结构

```
├── backend/               # FastAPI 后端
│   ├── app/
│   │   ├── main.py        # 应用入口
│   │   ├── models.py      # SQLAlchemy 数据模型
│   │   ├── schemas.py     # Pydantic 请求/响应
│   │   ├── auth.py        # JWT 认证与角色权限
│   │   ├── services.py    # 加班限额/审批/发布核心逻辑
│   │   ├── excel.py       # Excel 导出
│   │   ├── seed.py        # 内置示例数据
│   │   └── routers/       # API 路由
│   ├── requirements.txt
│   └── .env.example
├── frontend/              # Vue3 前端
│   └── src/
│       ├── api/           # Axios 封装
│       ├── stores/        # Pinia
│       ├── router/
│       ├── layouts/       # 主布局（角色菜单）
│       └── views/         # 登录/看板/员工/排班/加班/审批/清单
├── deploy/                # Docker 部署
│   ├── docker-compose.yml
│   ├── backend.Dockerfile
│   ├── frontend.Dockerfile
│   ├── nginx.conf
│   └── .env.example
├── 原始数据/              # Excel 原始数据（需求提供的模板/台账）
└── 需求说明.md
```

## 本地开发

后端（端口 8000）：

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

前端（端口 5173，自动代理 /api 到 8000）：

```bash
cd frontend
npm install
npm run dev
```

打开 http://localhost:5173

### 演示账号（密码均为 123456）

| 账号 | 角色 | 说明 |
|------|------|------|
| planner_zz | 车间计划员 | 组装车间，提报排班/加班 |
| director_zz | 车间主任 | 组装车间，审批超限加班 |
| planner_jg1 / director_jg1 | 计划员/主任 | 机加工一厂二厂 |
| planner_jg3 / director_jg3 | 计划员/主任 | 机加工三厂 |
| planner_zl / director_zl | 计划员/主任 | 质量部 |
| planner_kf / director_kf | 计划员/主任 | 库房 |
| manager | 生产管理部 | 审批、生成清单、导出、看板 |
| admin | 管理员 | 上帝视角 |

## 业务规则（核心）

- 加班限额：上半月（1-15）≤ 18h，下半月（16-月末）≤ 18h，当月 ≤ 36h
- **部门人数额度**：生产管理部可设置各部门/全部部门 每日/每周/每月 加班人数上限
- **跨部门联动**：生产管理部维护联动规则（如 机加工加班→质检配合），提报加班自动触发联动请求，被联动部门接受/拒绝形成闭环
- 分级审批：
  - 未超限 → 车间主任直接审批（计入累计）
  - 超个人限额 或 超部门人数额度 → 车间主任初审 → 生产管理部终审 → 计入累计
- 生产管理部「生成清单」后锁定该日期数据，可「解锁」允许各部门重新修改
- 周一至周四交付当日；周五交付当日 + 周六 + 周日
- 中班排班本身不是加班，加班小时默认空
- 组装车间合同号必填
- **加班费估算**：生产管理部设置基础时薪，延时按 1.5 倍、周末按 2 倍估算
- **仪表盘**：管理部/管理员看全生产部，车间主任看本部门；含 周/月/历史 人数、时长、周末占比、费用估算；个人加班时长均衡性图表支持 当周/当月/当年 + 班组/全车间 维度切换
- **每日截止时间约定**：联动发起截止（默认 15:00）、审核/提交截止（默认 16:00），生产管理部可配置。超时进入 15 分钟宽限期（前端倒计时提示），宽限期结束强制拦截（生产管理部不受限）
- **计划员仅排班录入/加班提报/联动请求**；车间主任保留工作台与员工管理

## 部署（阿里云 ECS）

见 `deploy/docker-compose.yml`：

```bash
cd deploy
cp .env.example .env   # 修改数据库密码与 SECRET_KEY
docker compose up -d --build
```

访问 http://服务器IP/

## API 文档

后端启动后访问 http://localhost:8000/docs（Swagger UI）。
