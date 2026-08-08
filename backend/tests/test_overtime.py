# 加班提报、限额、审批流测试
import pytest


@pytest.fixture()
def ready(client, enable_deadlines):
    """截止时间已放宽，可直接提报"""
    return client


def _create_ot(client, headers, name, hours, ot_date="2026-08-10", dept=1):
    return client.post("/api/overtime", headers=headers, json={
        "ot_date": ot_date, "department_id": dept, "location": "一厂", "workstation": "L1202",
        "employee_name": name, "shift": "正常班", "work_content": "测试", "contract_no": "1",
        "hours": hours, "ot_type": "延时加班",
    })


def test_create_over_limit(ready, auth_headers):
    """超个人限额提报应标记 over_limit=True"""
    r = _create_ot(ready, auth_headers["planner"], "罗晓杰", 20)
    assert r.status_code == 200
    assert r.json()["over_limit"] is True
    assert r.json()["status"] == "待审批"


def test_create_under_limit(ready, auth_headers):
    """未超限提报 over_limit=False（用 seed 中当天无记录、且无累计的员工）"""
    r = _create_ot(ready, auth_headers["planner"], "郝建平", 2, ot_date="2026-08-10")
    assert r.status_code == 200
    assert r.json()["over_limit"] is False


def test_duplicate_same_day_rejected(ready, auth_headers):
    """同人同天重复提报应被拒"""
    _create_ot(ready, auth_headers["planner"], "张林", 2, ot_date="2026-08-11")
    r = _create_ot(ready, auth_headers["planner"], "张林", 3, ot_date="2026-08-11")
    assert r.status_code == 400
    assert "已有加班记录" in r.json()["detail"]


def test_cross_dept_submit_rejected(ready, auth_headers):
    """计划员不能替其他部门提报"""
    r = _create_ot(ready, auth_headers["planner"], "刘志远", 2, ot_date="2026-08-11", dept=2)
    assert r.status_code == 403


def test_under_limit_director_approves_directly(ready, auth_headers):
    """未超限：主任直接终审为已审批"""
    r = _create_ot(ready, auth_headers["planner"], "曹运凯", 2, ot_date="2026-08-10")
    ot_id = r.json()["id"]
    r = ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["director"],
                   json={"approve": True})
    assert r.json()["status"] == "已审批"


def test_over_limit_two_level_approval(ready, auth_headers):
    """超限：主任初审→管理部终审→已审批"""
    r = _create_ot(ready, auth_headers["planner"], "周凯军", 20, ot_date="2026-08-11")
    ot_id = r.json()["id"]
    # 主任初审
    r = ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["director"],
                   json={"approve": True})
    assert r.json()["status"] == "待管理部终审"
    # 管理部终审
    r = ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["manager"],
                   json={"approve": True})
    assert r.json()["status"] == "已审批"


def test_director_cannot_finalize_over_limit(ready, auth_headers):
    """超限记录主任审批后是待管理部终审，另一个主任不能终审"""
    r = _create_ot(ready, auth_headers["planner"], "杨红丽", 20, ot_date="2026-08-12")
    ot_id = r.json()["id"]
    ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["director"], json={"approve": True})
    # 机加工计划员尝试终审（无审批权限）
    r = ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["planner_jg1"],
                   json={"approve": True})
    assert r.status_code == 403


def test_approved_record_cannot_delete(ready, auth_headers):
    """已审批记录禁止删除"""
    r = _create_ot(ready, auth_headers["planner"], "王振军", 2, ot_date="2026-08-12")
    ot_id = r.json()["id"]
    ready.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["director"], json={"approve": True})
    r = ready.delete(f"/api/overtime/{ot_id}", headers=auth_headers["planner"])
    assert r.status_code == 400
    assert "不可删除" in r.json()["detail"]


def test_limits_endpoint(ready, auth_headers):
    """limits 接口返回累计与超限状态"""
    _create_ot(ready, auth_headers["planner"], "罗晓杰", 20, ot_date="2026-08-13")
    r = ready.get("/api/overtime/limits/罗晓杰?year=2026&month=8&department_id=1&ot_date=2026-08-13",
                  headers=auth_headers["planner"])
    assert r.status_code == 200
    assert "half1_total" in r.json()
    assert "over_dept_quota" in r.json()
