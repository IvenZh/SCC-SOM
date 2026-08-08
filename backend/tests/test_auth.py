# 认证与权限测试
def test_login_success(client):
    r = client.post("/api/auth/login", data={"username": "manager", "password": "123456"})
    assert r.status_code == 200
    assert "access_token" in r.json()


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", data={"username": "manager", "password": "wrong"})
    assert r.status_code == 401


def test_me_requires_auth(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_me_returns_role(client, auth_headers):
    r = client.get("/api/auth/me", headers=auth_headers["manager"])
    assert r.status_code == 200
    assert r.json()["role"] == "management"


def test_planner_cannot_access_quota(client, auth_headers):
    """计划员无权访问管理部功能"""
    r = client.get("/api/quotas", headers=auth_headers["planner"])
    assert r.status_code == 403


def test_planner_cannot_access_dashboard(client, auth_headers):
    r = client.get("/api/dashboard", headers=auth_headers["planner"])
    assert r.status_code == 403
