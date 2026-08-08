# 部门额度、联动、历史回顾测试
def test_quota_management(client, auth_headers):
    """管理部可设置/查询额度，计划员不可"""
    r = client.post("/api/quotas", headers=auth_headers["manager"],
                    json={"department_id": 1, "period": "week", "max_people": 5, "enabled": True})
    assert r.status_code == 200
    r = client.get("/api/quotas", headers=auth_headers["manager"])
    assert r.status_code == 200
    # 计划员无权
    r = client.get("/api/quotas", headers=auth_headers["planner"])
    assert r.status_code == 403


def test_linkage_auto_trigger(client, auth_headers, enable_deadlines):
    """库房提报加班应自动触发 库房→组装 联动请求"""
    r = client.post("/api/overtime", headers=auth_headers["planner_kf"], json={
        "ot_date": "2026-08-12", "department_id": 5, "location": "一厂", "workstation": "库房",
        "employee_name": "王金", "shift": "正常班", "work_content": "出库", "contract_no": "",
        "hours": 8, "ot_type": "节假日加班",
    })
    assert r.status_code == 200
    # 组装计划员应看到待处理联动请求
    r = client.get("/api/linkage/requests", headers=auth_headers["planner"])
    pending = [x for x in r.json() if x["status"] == "待处理"]
    assert len(pending) >= 1


def test_linkage_respond_loop(client, auth_headers):
    """被联动方可接受/拒绝，形成闭环"""
    # 直接创建一条发给组装的联动请求
    r = client.post("/api/linkage/requests", headers=auth_headers["planner_kf"], json={
        "ot_date": "2026-08-12", "to_dept_id": 1, "ot_type": "节假日加班", "note": "需要组装配合",
    })
    assert r.status_code == 200
    req_id = r.json()["id"]
    # 组装接受
    r = client.post(f"/api/linkage/requests/{req_id}/respond", headers=auth_headers["planner"],
                    json={"accept": True, "comment": "已安排"})
    assert r.json()["status"] == "已接受"
    # 重复响应应被拒
    r = client.post(f"/api/linkage/requests/{req_id}/respond", headers=auth_headers["planner"],
                    json={"accept": False})
    assert r.status_code == 400


def test_linkage_timing_reject(client, auth_headers, enable_deadlines):
    """被发起方已提交加班时，联动请求自动拒绝"""
    # 组装先给 张林 提报 8/13 加班
    client.post("/api/overtime", headers=auth_headers["planner"], json={
        "ot_date": "2026-08-13", "department_id": 1, "location": "一厂", "workstation": "L1202",
        "employee_name": "张林", "shift": "正常班", "work_content": "测试", "contract_no": "1",
        "hours": 2, "ot_type": "延时加班",
    })
    # 库房向组装发起 8/13 联动 -> 组装已有提交，应自动拒绝
    r = client.post("/api/linkage/requests", headers=auth_headers["planner_kf"], json={
        "ot_date": "2026-08-13", "to_dept_id": 1, "ot_type": "延时加班", "note": "需要组装配合",
    })
    assert r.status_code == 200
    assert r.json()["status"] == "已拒绝"
    assert "不赶趟" in r.json()["response_comment"]


def test_history_director_scope(client, auth_headers):
    """主任回顾历史只含本部门"""
    r = client.get("/api/history/overtime?year=2026&month=8", headers=auth_headers["director"])
    assert r.status_code == 200
    for row in r.json():
        assert row["department_name"] == "组装"


def test_history_planner_forbidden(client, auth_headers):
    """计划员无权回顾历史"""
    r = client.get("/api/history/overtime?year=2026&month=8", headers=auth_headers["planner"])
    assert r.status_code == 403


def test_balance_team_filter(client, auth_headers, enable_deadlines):
    """均衡图按班组过滤"""
    # 提报并审批一条 SED/定位器组 成员
    r = client.post("/api/overtime", headers=auth_headers["planner"], json={
        "ot_date": "2026-08-10", "department_id": 1, "location": "二厂", "workstation": "SED",
        "employee_name": "宋乐", "shift": "正常班", "work_content": "定位器", "contract_no": "1",
        "hours": 2, "ot_type": "延时加班",
    })
    ot_id = r.json()["id"]
    client.post(f"/api/overtime/{ot_id}/approve", headers=auth_headers["director"], json={"approve": True})

    r = client.get("/api/balance?period=month&scope=team&team=SED/定位器组", headers=auth_headers["director"])
    assert r.status_code == 200
    names = [e["name"] for e in r.json()["employees"]]
    assert "宋乐" in names
