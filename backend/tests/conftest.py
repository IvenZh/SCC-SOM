# pytest 配置与共享 fixture
import os
import sys
import tempfile

# 让 pytest 能导入 backend 包
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

# 用临时文件 SQLite（内存 :memory: 在多连接下不共享，会导致建表/查询各连各的库）
_TEST_DB = os.path.join(tempfile.gettempdir(), "som_test_pytest.db")
if os.path.exists(_TEST_DB):
    os.remove(_TEST_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, engine, SessionLocal
from app.seed import create_initial_data


def _login(client, username, password="123456"):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, f"登录失败 {username}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def client():
    """测试客户端：会话级建表 + seed"""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    create_initial_data(db)
    db.close()

    with TestClient(app) as c:
        yield c

    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def auth_headers(client):
    """返回各角色的 Authorization header"""
    return {
        "planner": _login(client, "planner_zz"),
        "director": _login(client, "director_zz"),
        "manager": _login(client, "manager"),
        "admin": _login(client, "admin"),
        "planner_kf": _login(client, "planner_kf"),
        "planner_jg1": _login(client, "planner_jg1"),
    }


@pytest.fixture(autouse=True)
def _clean_business_data(client):
    """每个测试前清理易变业务数据，避免跨测试/跨文件污染。

    清空每日产生的记录（加班/排班/联动请求/月度累计/发布），
    但保留 seed 的基础配置（部门/员工/用户/联动规则/部门额度），
    让每个测试从干净的种子状态开始。
    """
    from app.database import SessionLocal
    from app.models import (
        OvertimeRecord, ShiftRecord, LinkageRequest,
        EmployeeMonthlyTotal, PublishRecord,
    )

    def _clean():
        db = SessionLocal()
        try:
            db.query(LinkageRequest).delete()
            db.query(OvertimeRecord).delete()
            db.query(ShiftRecord).delete()
            db.query(EmployeeMonthlyTotal).delete()
            db.query(PublishRecord).delete()
            db.commit()
        finally:
            db.close()

    _clean()
    yield
    _clean()


@pytest.fixture()
def enable_deadlines(client):
    """把截止时间设到未来，避免 deadline 拦截干扰测试"""
    mh = _login(client, "manager")
    client.put("/api/settings/submit_deadline", headers=mh, json={"key": "submit_deadline", "value": "23:59"})
    client.put("/api/settings/linkage_deadline", headers=mh, json={"key": "linkage_deadline", "value": "23:59"})
    return mh
