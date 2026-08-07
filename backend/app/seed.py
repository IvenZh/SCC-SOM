# 初始化数据库：建表 + 内置示例数据（部门、用户、员工、示例排班/加班）
from datetime import date, timedelta

from sqlalchemy.orm import Session

from . import models
from .auth import hash_password
from .models import (
    Department,
    Employee,
    User,
    ShiftRecord,
    OvertimeRecord,
    DepartmentQuota,
    LinkageRule,
    SystemSetting,
    ROLE_PLANNER,
    ROLE_DIRECTOR,
    ROLE_MANAGEMENT,
    ROLE_ADMIN,
    OT_TYPE_WEEKDAY,
    OT_TYPE_WEEKEND,
)


def create_initial_data(db: Session):
    """创建内置示例数据（幂等：已存在则跳过）"""
    # ---- 部门 ----
    dept_data = [
        ("组装", "赵峰"),
        ("机加工一厂二厂", "张蛟"),
        ("机加工三厂", "刘锟志"),
        ("质量部", "李硕"),
        ("库房", "任建军"),
    ]
    depts = {}
    for name, director in dept_data:
        dept = db.query(Department).filter_by(name=name).first()
        if dept is None:
            dept = Department(name=name, director_name=director)
            db.add(dept)
            db.flush()
        depts[name] = dept

    # ---- 用户 ----
    users_data = [
        # 组装车间
        ("planner_zz", "123456", "赵计划", ROLE_PLANNER, "组装"),
        ("director_zz", "123456", "赵峰", ROLE_DIRECTOR, "组装"),
        # 机加工一厂二厂
        ("planner_jg1", "123456", "张计划", ROLE_PLANNER, "机加工一厂二厂"),
        ("director_jg1", "123456", "张蛟", ROLE_DIRECTOR, "机加工一厂二厂"),
        # 机加工三厂
        ("planner_jg3", "123456", "刘计划", ROLE_PLANNER, "机加工三厂"),
        ("director_jg3", "123456", "刘锟志", ROLE_DIRECTOR, "机加工三厂"),
        # 质量部
        ("planner_zl", "123456", "李计划", ROLE_PLANNER, "质量部"),
        ("director_zl", "123456", "李硕", ROLE_DIRECTOR, "质量部"),
        # 库房
        ("planner_kf", "123456", "任计划", ROLE_PLANNER, "库房"),
        ("director_kf", "123456", "任建军", ROLE_DIRECTOR, "库房"),
        # 生产管理部
        ("manager", "123456", "生产管理部", ROLE_MANAGEMENT, None),
        ("admin", "123456", "管理员", ROLE_ADMIN, None),
    ]
    for username, pwd, display, role, dept_name in users_data:
        user = db.query(User).filter_by(username=username).first()
        if user is None:
            user = User(
                username=username,
                password_hash=hash_password(pwd),
                display_name=display,
                role=role,
                department_id=depts.get(dept_name).id if dept_name else None,
            )
            db.add(user)

    # ---- 组装车间示例员工 ----
    assembly = depts["组装"]
    sample_employees = [
        ("宋乐", "工人", "定位器&SED", "SED/定位器组", "二厂", "二层"),
        ("颜洪伟", "工人", "定位器&SED", "SED/定位器组", "二厂", "二层"),
        ("王振军", "工人", "定位器&SED", "SED/定位器组", "二厂", "二层"),
        ("杨红丽", "工人", "L1206", "小阀1组", "一厂", "一层"),
        ("曹运凯", "班长", "大阀", "大阀组", "二厂", "二层"),
        ("张林", "工人", "大阀", "大阀组", "二厂", "二层"),
        ("冀小松", "工人", "法图那", "预组装组", "三厂", "一层"),
        ("郑晨", "工人", "L1201&洁净室", "小阀1组", "一厂", "一层"),
        ("曹飞", "工人", "L1202&洁净室", "小阀1组", "一厂", "一层"),
        ("罗晓杰", "工人", "L1202", "小阀1组", "一厂", "一层"),
        ("周凯军", "工人", "L1204", "小阀2组", "一厂", "一层"),
        ("郝建平", "工人", "L1205", "小阀2组", "一厂", "一层"),
        ("刘景成", "工人", "L1206", "小阀2组", "一厂", "一层"),
    ]
    for name, pos, ws, team, factory, floor in sample_employees:
        if db.query(Employee).filter_by(department_id=assembly.id, name=name).first() is None:
            db.add(Employee(
                department_id=assembly.id,
                name=name,
                position=pos,
                workstation=ws,
                team=team,
                factory=factory,
                floor=floor,
                workshop="组装车间",
            ))

    # ---- 机加工一厂二厂示例员工 ----
    jg1 = depts["机加工一厂二厂"]
    for name, pos, ws, factory, floor in [
        ("刘志远", "工人", "BW MCT1250", "二厂", "一层"),
        ("王良", "工人", "OKUMA B750", "二厂", "一层"),
        ("马建伟", "工人", "OKUMA LB45", "二厂", "一层"),
        ("刘杰", "工人", "CP8000", "二厂", "一层"),
        ("康风伟", "班长", "BW MCT1250", "二厂", "一层"),
        ("吴景辉", "工人", "OKUMA LB45", "二厂", "一层"),
        ("郭强", "工人", "CP8000", "二厂", "一层"),
    ]:
        if db.query(Employee).filter_by(department_id=jg1.id, name=name).first() is None:
            db.add(Employee(
                department_id=jg1.id, name=name, position=pos,
                workstation=ws, factory=factory, floor=floor, workshop="机加工车间老厂",
            ))

    # ---- 机加工三厂示例员工 ----
    jg3 = depts["机加工三厂"]
    for name, pos, ws, floor in [
        ("张福利", "工人", "M1010&M1002 H6", "一层"),
        ("吴金桥", "工人", "M1008 MAZAK68", "一层"),
        ("贾波", "工人", "M1009 MAZAK68", "一层"),
    ]:
        if db.query(Employee).filter_by(department_id=jg3.id, name=name).first() is None:
            db.add(Employee(
                department_id=jg3.id, name=name, position=pos,
                workstation=ws, factory="三厂", floor=floor, workshop="机加工车间三厂",
            ))

    # ---- 质量部 / 库房示例员工 ----
    zl = depts["质量部"]
    for name, pos in [("李舵", "工人"), ("冯俊强", "工人"), ("王保强", "工人"), ("武自鹏", "工人"), ("李友", "班长"), ("魏斌", "工人")]:
        if db.query(Employee).filter_by(department_id=zl.id, name=name).first() is None:
            db.add(Employee(department_id=zl.id, name=name, position=pos, workshop="质量部", factory="一厂", floor="一层"))

    kf = depts["库房"]
    for name, pos, ws in [("王金", "工人", "一层出入库区"), ("耿明臣", "工人", "一层出入库区")]:
        if db.query(Employee).filter_by(department_id=kf.id, name=name).first() is None:
            db.add(Employee(department_id=kf.id, name=name, position=pos, workstation=ws, workshop="库房", factory="一厂", floor="一层"))

    # ---- 部门人数额度（示例：默认宽松，便于演示超限审批） ----
    default_quotas = [
        (None, "day", 1000),    # 全部门每日
        (None, "week", 1000),   # 全部门每周
        (None, "month", 1000),  # 全部门每月
        (assembly.id, "day", 50),  # 组装每日 50 人（演示超部门额度）
        (assembly.id, "week", 100),
        (assembly.id, "month", 200),
        (zl.id, "day", 50),
        (zl.id, "week", 100),
        (zl.id, "month", 200),
    ]
    for dept_id, period, max_people in default_quotas:
        if db.query(DepartmentQuota).filter_by(department_id=dept_id, period=period).first() is None:
            db.add(DepartmentQuota(department_id=dept_id, period=period, max_people=max_people, enabled=True))

    # ---- 跨部门联动规则（示例） ----
    # 机加工加班 → 质检配合；库房出库 → 组装配合；组装焊接 → 机加工配合
    linkage_rule_data = [
        (depts["机加工一厂二厂"].id, depts["质量部"].id, "机加工加班需质检配合巡检/探伤"),
        (depts["机加工三厂"].id, depts["质量部"].id, "机加工三厂加班需质检配合"),
        (depts["库房"].id, depts["组装"].id, "周末库房出库需组装人员配合"),
        (depts["组装"].id, depts["机加工一厂二厂"].id, "组装需焊接时需机加工配合"),
    ]
    for from_id, to_id, note in linkage_rule_data:
        if db.query(LinkageRule).filter_by(from_dept_id=from_id, to_dept_id=to_id).first() is None:
            db.add(LinkageRule(from_dept_id=from_id, to_dept_id=to_id, note=note, enabled=True))

    # ---- 系统设置：基础时薪（加班费估算用） ----
    if db.query(SystemSetting).filter_by(key="base_hourly_rate").first() is None:
        db.add(SystemSetting(key="base_hourly_rate", value="30"))
    # ---- 每日截止时间约定 ----
    if db.query(SystemSetting).filter_by(key="linkage_deadline").first() is None:
        db.add(SystemSetting(key="linkage_deadline", value="15:00"))
    if db.query(SystemSetting).filter_by(key="submit_deadline").first() is None:
        db.add(SystemSetting(key="submit_deadline", value="16:00"))

    db.flush()

    # ---- 示例数据：今日中班排班（计划员录入） ----
    today = date.today()
    sample_shifts = [
        (depts["机加工一厂二厂"], "二厂", "BW MCT1250", "刘志远", "中班", "开票20寸阀体"),
        (depts["机加工一厂二厂"], "二厂", "OKUMA B750", "王良", "中班", "开票合同蝶阀阀体"),
        (depts["机加工一厂二厂"], "二厂", "OKUMA LB45", "马建伟", "中班", "开票合同棒料阀体"),
        (depts["组装"], "一厂", "L1201&洁净室", "郑晨", "中班", "3248"),
        (depts["组装"], "一厂", "L1202&洁净室", "曹飞", "中班", "3248"),
        (depts["库房"], "一厂", "一层出入库区", "王金", "中班", "毛坯出库"),
        (depts["库房"], "一厂", "一层出入库区", "耿明臣", "中班", "拆箱入库"),
    ]
    for dept, loc, ws, name, shift, content in sample_shifts:
        exists = (
            db.query(ShiftRecord)
            .filter_by(shift_date=today, department_id=dept.id, employee_name=name)
            .first()
        )
        if exists is None:
            db.add(ShiftRecord(
                shift_date=today, department_id=dept.id, location=loc,
                workstation=ws, employee_name=name, shift=shift,
                work_content=content, status=models.STATUS_PENDING,
            ))

    # ---- 示例数据：今日延时加班（含一条超限进待审批） ----
    # 先给 宋乐 初始化累计 10h，再提报 2h -> 未超；给 冀小松 累计 17h 再提报 2h -> 超限
    from .services import get_monthly_total, compute_limits

    _init_monthly(db, assembly.id, "宋乐", today.year, today.month, half1=10)
    _init_monthly(db, assembly.id, "冀小松", today.year, today.month, half1=17)

    sample_ot = [
        (depts["组装"], "二厂", "定位器&SED", "宋乐", "正常班", "3730定位器", "1166546", 2, OT_TYPE_WEEKDAY),
        (depts["组装"], "二厂", "定位器&SED", "颜洪伟", "正常班", "3730定位器", "1166546", 2, OT_TYPE_WEEKDAY),
        (depts["组装"], "二厂", "定位器&SED", "王振军", "正常班", "3730定位器", "1166546", 2, OT_TYPE_WEEKDAY),
        # 超限：冀小松 17+2=19 > 18
        (depts["组装"], "三厂", "法图那", "冀小松", "正常班", "BV1202", "1167321", 2, OT_TYPE_WEEKDAY),
    ]
    for dept, loc, ws, name, shift, content, contract, hours, ot_type in sample_ot:
        exists = (
            db.query(OvertimeRecord)
            .filter_by(ot_date=today, department_id=dept.id, employee_name=name)
            .first()
        )
        if exists is not None:
            continue
        limits = compute_limits(db, name, dept.id, today, hours)
        rec = OvertimeRecord(
            ot_date=today, department_id=dept.id, location=loc, workstation=ws,
            employee_name=name, shift=shift, work_content=content,
            contract_no=contract, hours=hours, ot_type=ot_type,
            half_key=limits["half_key"],
            half_total_before=limits["half_total_before"],
            over_limit=limits["over_limit"],
            status=models.STATUS_PENDING,
        )
        db.add(rec)
    db.flush()
    db.commit()


def _init_monthly(db, dept_id, name, year, month, half1=0.0, half2=0.0):
    """初始化月度累计（幂等）：直接写入累计值并落库"""
    from .services import get_monthly_total

    row = get_monthly_total(db, name, dept_id, year, month)
    if row.half1_total == 0 and row.half2_total == 0 and half1:
        row.half1_total = half1
        row.month_total = half1 + half2
        db.add(row)
        db.flush()
