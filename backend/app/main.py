# SOM 排班 & 加班管理系统 — FastAPI 应用入口
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine, SessionLocal
from .routers import auth, employees, shifts, overtime, publish, linkage, settings, history


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时建表并写入示例数据
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        from .seed import create_initial_data

        create_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SOM 排班 & 加班管理系统",
    description="Samson 生产部排班与加班管理小程序 API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS：开发阶段允许所有来源（前端 Vite dev server 域名）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
