# SOM 排班 & 加班管理系统 — FastAPI 应用入口
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from .database import Base, engine, SessionLocal
from .routers import auth, employees, shifts, overtime, publish, linkage, settings, history


def init_db_once():
    """建表 + 写入示例数据，通过文件锁保证多 worker 并发时只执行一次。

    gunicorn 多 worker 会各自执行 lifespan，必须串行化建表/seed。
    """
    import fcntl

    lock_path = os.getenv("DB_INIT_LOCK", "/tmp/som-db-init.lock")
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            from .seed import create_initial_data

            create_initial_data(db)
        finally:
            db.close()
    finally:
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时建表并写入示例数据（多 worker 安全）
    init_db_once()
    yield


app = FastAPI(
    title="SOM 排班 & 加班管理系统",
    description="Samson 生产部排班与加班管理小程序 API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS：开发默认全开；生产从 CORS_ORIGINS 环境变量读取（逗号分隔）
cors_origins_env = os.getenv("CORS_ORIGINS", "")
if cors_origins_env:
    cors_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]
else:
    cors_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """为 API 响应添加基础安全头，缓解 XSS / 点击劫持 / MIME 嗅探风险"""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none';",
        )
        return response


app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(shifts.router)
app.include_router(overtime.router)
app.include_router(publish.router)
app.include_router(linkage.router)
app.include_router(settings.router)
app.include_router(history.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
