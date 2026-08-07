# 数据库连接与会话管理
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 开发环境 SQLite；生产环境通过环境变量 DATABASE_URL 注入 MySQL（见 .env.example）
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./som.db",
)

# SQLite 需要 check_same_thread=False 以配合 FastAPI 多线程使用
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI 依赖：请求级数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
