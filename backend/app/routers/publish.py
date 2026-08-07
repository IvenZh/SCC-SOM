# 生产管理部：清单生成、锁定、Excel 导出、月度汇总、看板
import io
from datetime import date, timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    OvertimeRecord,
    ShiftRecord,
    User,
    PublishRecord,
    Department,
    Employee,
    EmployeeMonthlyTotal,
    DepartmentQuota,
    OT_TYPE_WEEKDAY,
    OT_TYPE_WEEKEND,
    STATUS_APPROVED,
    STATUS_DIRECTOR_APPROVED,
    STATUS_PENDING,
    STATUS_PUBLISHED,
)
from ..schemas import MonthlySummaryRow, QuotaItem, QuotaOut
from ..auth import get_current_user
from ..services import publish_daily, count_people_in_period
from ..excel import build_overtime_excel, build_shift_excel, build_monthly_summary_excel
from .settings import get_setting

router = APIRouter(prefix="/api", tags=["生产管理部"])


def _require_management(user: User):
    if user.role not in ("management", "admin"):
        raise HTTPException(status_code=403, detail="仅生产管理部可操作")


# ---------- 清单生成与锁定 ----------

@router.post("/publish")
def publish(
    req: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """生成清单并锁定日期：{date: 'YYYY-MM-DD', ot_type: optional}"""
    _require_management(user)
    try:
        d = date.fromisoformat(req["date"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=400, detail="日期格式错误")
    ot_type = req.get("ot_type")
    rec = publish_daily(db, d, ot_type)
    return {"ok": True, "publish_date": d.isoformat(), "date_scope": rec.date_scope}


@router.get("/publish")
def list_publishes(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """已生成清单的日期列表"""
    _require_management(user)
    rows = db.query(PublishRecord).order_by(PublishRecord.publish_date.desc()).all()
    return [
        {"publish_date": r.publish_date.isoformat(), "date_scope": r.date_scope, "status": r.status}
        for r in rows
    ]


@router.delete("/publish/{publish_date}")
def unpublish(
    publish_date: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """解锁已锁定日期（生产管理部授权后允许再次变更）"""
    _require_management(user)
    try:
        d = date.fromisoformat(publish_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误")
    rec = db.query(PublishRecord).filter_by(publish_date=d).first()
    if rec:
        db.delete(rec)
    # 解锁加班与排班
    db.query(OvertimeRecord).filter_by(ot_date=d).update({"locked": False, "published": False})
    db.query(ShiftRecord).filter_by(shift_date=d).update({"locked": False})
    db.commit()
    return {"ok": True, "unlocked": d.isoformat()}


# ---------- Excel 导出 ----------

def _date_title(d: date, ot_type: str = None) -> str:
    month_day = f"{d.month}月{d.day:02d}日"
    if ot_type == OT_TYPE_WEEKDAY:
        return f"生产部延时加班表({month_day})"
    if ot_type == OT_TYPE_WEEKEND:
        return f"生产车间周末加班表({month_day})"
    return f"生产部加班表({month_day})"


def _shift_title(d: date) -> str:
    return f"生产车间中班排班表({d.month}月{d.day:02d}日)"


@router.get("/export/overtime")
def export_overtime(
    ot_date: str,
    ot_type: str = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """导出加班清单 Excel"""
    _require_management(user)
    try:
        d = date.fromisoformat(ot_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误")
    q = db.query(OvertimeRecord).filter(OvertimeRecord.ot_date == d)
    if ot_type:
        q = q.filter(OvertimeRecord.ot_type == ot_type)
    rows = q.all()
    title = _date_title(d, ot_type)
    data = build_overtime_excel(rows, title, ot_type or "")
    filename = f"加班表_{d.isoformat()}.xlsx"
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.get("/export/shift")
def export_shift(
    shift_date: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """导出中班排班清单 Excel"""
    _require_management(user)
    try:
        d = date.fromisoformat(shift_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误")
    rows = db.query(ShiftRecord).filter(ShiftRecord.shift_date == d).all()
    data = build_shift_excel(rows, _shift_title(d))
    filename = f"排班表_{d.isoformat()}.xlsx"
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


# ---------- 月度汇总 ----------

@router.get("/summary/monthly")
def monthly_summary(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """月度汇总（按部门）：上半月/下半月/月累计/延时/节假日/记录数"""
    _require_management(user)
    depts = db.query(Department).all()
    rows = []
    for dept in depts:
        agg = (
            db.query(
                func.coalesce(func.sum(EmployeeMonthlyTotal.half1_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.half2_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.month_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.weekday_hours), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.weekend_hours), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.record_count), 0),
            )
            .filter_by(department_id=dept.id, year=year, month=month)
            .first()
        )
        rows.append(MonthlySummaryRow(
            department_name=dept.name,
            half1_total=agg[0],
            half2_total=agg[1],
            month_total=agg[2],
            weekday_hours=agg[3],
            weekend_hours=agg[4],
            record_count=agg[5],
        ))
    return rows


@router.get("/summary/monthly/export")
def export_monthly_summary(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_management(user)
    depts = db.query(Department).all()
    rows = []
    for dept in depts:
        agg = (
            db.query(
                func.coalesce(func.sum(EmployeeMonthlyTotal.half1_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.half2_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.month_total), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.weekday_hours), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.weekend_hours), 0),
                func.coalesce(func.sum(EmployeeMonthlyTotal.record_count), 0),
            )
            .filter_by(department_id=dept.id, year=year, month=month)
            .first()
        )
        rows.append(MonthlySummaryRow(
            department_name=dept.name,
            half1_total=agg[0], half2_total=agg[1], month_total=agg[2],
            weekday_hours=agg[3], weekend_hours=agg[4], record_count=agg[5],
        ))
    data = build_monthly_summary_excel(rows, year, month)
    filename = f"月度汇总_{year}-{month:02d}.xlsx"
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


# ---------- 看板 ----------

def _stats_period(db: Session, department_id: int, start: date, end: date):
    """统计某部门某时间段的加班人数（去重）、总时长、周末时长与费用估算"""
    q = db.query(
        func.count(func.distinct(OvertimeRecord.employee_name)),
        func.coalesce(func.sum(OvertimeRecord.hours), 0.0),
        func.coalesce(
            func.sum(case((OvertimeRecord.ot_type == OT_TYPE_WEEKEND, OvertimeRecord.hours), else_=0.0)), 0.0
        ),
    ).filter(
        OvertimeRecord.ot_date >= start,
        OvertimeRecord.ot_date <= end,
        OvertimeRecord.status.in_([STATUS_APPROVED, STATUS_PUBLISHED]),
    )
    if department_id is not None:
        q = q.filter(OvertimeRecord.department_id == department_id)
    people, hours, weekend_hours = q.first()
    hours = hours or 0
    weekend_hours = weekend_hours or 0
    base_rate = get_setting(db, "base_hourly_rate", "30")
    try:
        rate = float(base_rate or 30)
    except ValueError:
        rate = 30
    weekday_h = max(hours - weekend_hours, 0)
    cost = round(weekday_h * rate * 1.5 + weekend_hours * rate * 2.0, 0)
    return {
        "people": people or 0,
        "hours": round(hours, 1),
        "weekend_hours": round(weekend_hours, 1),
        "cost_estimate": cost,
    }


def _week_range(today: date):
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


@router.get("/dashboard")
def dashboard(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """仪表盘：全生产部/各部门的周、月、历史累计加班人数与时长（管理部/管理员/车间主任可用）"""
    # 权限：管理部/管理员看全量；车间主任看本部门
    is_full = user.role in ("management", "admin")
    if not is_full and user.role != "director":
        raise HTTPException(status_code=403, detail="无权查看看板")
    scope_dept = None if is_full else user.department_id

    today = date.today()
    week_start, week_end = _week_range(today)
    month_start = today.replace(day=1)
    hist_start = date(2000, 1, 1)

    # 全量/本部门 统计
    stats = {
        "today": _stats_period(db, scope_dept, today, today),
        "week": _stats_period(db, scope_dept, week_start, week_end),
        "month": _stats_period(db, scope_dept, month_start, _last_day(today)),
        "history": _stats_period(db, scope_dept, hist_start, today),
    }

    # 各部门统计（仅管理部）
    by_department = []
    if is_full:
        for dept in db.query(Department).all():
            by_department.append({
                "department": dept.name,
                "week": _stats_period(db, dept.id, week_start, week_end),
                "month": _stats_period(db, dept.id, month_start, _last_day(today)),
                "history": _stats_period(db, dept.id, hist_start, today),
            })

    # 计数类
    total_ot = db.query(func.count(OvertimeRecord.id))
    if scope_dept:
        total_ot = total_ot.filter(OvertimeRecord.department_id == scope_dept)
    pending_q = db.query(func.count(OvertimeRecord.id)).filter(OvertimeRecord.status == STATUS_PENDING)
    dir_pending_q = db.query(func.count(OvertimeRecord.id)).filter(OvertimeRecord.status == STATUS_DIRECTOR_APPROVED)
    if scope_dept:
        pending_q = pending_q.filter(OvertimeRecord.department_id == scope_dept)
        dir_pending_q = dir_pending_q.filter(OvertimeRecord.department_id == scope_dept)
    total_shifts = db.query(func.count(ShiftRecord.id))
    if scope_dept:
        total_shifts = total_shifts.filter(ShiftRecord.department_id == scope_dept)

    return {
        "scope": "all" if is_full else user.department.name if user.department else "dept",
        "total_overtime": total_ot.scalar(),
        "pending_overtime": pending_q.scalar(),
        "director_pending_overtime": dir_pending_q.scalar(),
        "total_shifts": total_shifts.scalar(),
        "stats": stats,
        "by_department": by_department,
        "base_rate": get_setting(db, "base_hourly_rate", "30"),
        "overtime_by_department": [
            {"name": d["department"], "count": d["week"]["people"]} for d in by_department
        ],
    }


def _last_day(today: date):
    import calendar

    return today.replace(day=calendar.monthrange(today.year, today.month)[1])


# ---------- 部门人数额度管理 ----------

@router.get("/quotas", response_model=list[QuotaOut])
def list_quotas(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """部门人数额度列表（管理部）"""
    _require_management(user)
    rows = db.query(DepartmentQuota).order_by(DepartmentQuota.id).all()
    out = []
    for r in rows:
        dept_name = None
        if r.department_id:
            d = db.get(Department, r.department_id)
            dept_name = d.name if d else None
        out.append(QuotaOut(
            id=r.id, department_id=r.department_id, department_name=dept_name,
            period=r.period, max_people=r.max_people, enabled=r.enabled,
        ))
    return out


@router.post("/quotas", response_model=QuotaOut)
def upsert_quota(
    data: QuotaItem,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """新增或更新部门人数额度（管理部）"""
    _require_management(user)
    row = (
        db.query(DepartmentQuota)
        .filter_by(department_id=data.department_id, period=data.period)
        .first()
    )
    if row is None:
        row = DepartmentQuota(department_id=data.department_id, period=data.period)
        db.add(row)
    row.max_people = data.max_people
    row.enabled = data.enabled
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    dept_name = db.get(Department, row.department_id).name if row.department_id else None
    return QuotaOut(
        id=row.id, department_id=row.department_id, department_name=dept_name,
        period=row.period, max_people=row.max_people, enabled=row.enabled,
    )


@router.delete("/quotas/{quota_id}")
def delete_quota(
    quota_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_management(user)
    row = db.get(DepartmentQuota, quota_id)
    if row is None:
        raise HTTPException(status_code=404, detail="额度不存在")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------- 班组/个人加班均衡性 ----------

@router.get("/balance")
def balance(
    period: str = "month",  # week / month / year
    scope: str = "team",  # team / all
    team: str = None,  # 班组名称（scope=team 时生效，空=本部门所有班组）
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """个人加班时长分布（均衡性），含周末加班占比、费用估算。

    时间维度：week/month/year；人员范围：team（班组）/all（全车间）。
    选择班组后显示该班组所有人员加班情况；选择全车间显示本部门所有人。
    数据含各人 总时长、周末时长、周末占比；并按基础时薪估算费用。
    """
    if user.role not in ("director", "management", "admin"):
        raise HTTPException(status_code=403, detail="无权查看")
    today = date.today()
    if period == "week":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
    elif period == "year":
        start = date(today.year, 1, 1)
        end = date(today.year, 12, 31)
    else:
        start = today.replace(day=1)
        end = _last_day(today)

    # 确定过滤的部门与班组
    dept_id = user.department_id if user.role == "director" else None
    team_filter = None
    if user.role == "director" and scope == "team" and team:
        # 验证该班组属于当前部门
        emp_in_team = (
            db.query(Employee.id)
            .filter(
                Employee.department_id == user.department_id,
                Employee.team == team,
            )
            .first()
        )
        if emp_in_team:
            team_filter = team
        else:
            raise HTTPException(status_code=400, detail="该班组不属于当前部门")

    q = db.query(
        OvertimeRecord.employee_name,
        OvertimeRecord.department_id,
        OvertimeRecord.ot_type,
        func.coalesce(func.sum(OvertimeRecord.hours), 0.0),
    ).filter(
        OvertimeRecord.ot_date >= start,
        OvertimeRecord.ot_date <= end,
        OvertimeRecord.status.in_([STATUS_APPROVED, STATUS_PUBLISHED]),
    )
    if dept_id is not None:
        q = q.filter(OvertimeRecord.department_id == dept_id)
    q = q.group_by(OvertimeRecord.employee_name, OvertimeRecord.department_id, OvertimeRecord.ot_type)
    rows = q.all()

    # 按人聚合（总时长 + 周末时长），同时记录班组
    agg = {}
    for name, dept_id_row, ot_type, hours in rows:
        if name not in agg:
            emp = db.query(Employee).filter_by(department_id=dept_id_row, name=name).first()
            agg[name] = {
                "name": name,
                "department": db.get(Department, dept_id_row).name if db.get(Department, dept_id_row) else "",
                "team": emp.team if emp else "",
                "total_hours": 0.0,
                "weekend_hours": 0.0,
            }
        agg[name]["total_hours"] += hours or 0
        if ot_type == OT_TYPE_WEEKEND:
            agg[name]["weekend_hours"] += hours or 0

    # 按班组过滤（scope=team 且指定了 team）
    if team_filter:
        agg = {k: v for k, v in agg.items() if v["team"] == team_filter}

    data = []
    for v in agg.values():
        total = round(v["total_hours"], 1)
        weekend = round(v["weekend_hours"], 1)
        data.append({
            "name": v["name"],
            "department": v["department"],
            "team": v["team"],
            "total_hours": total,
            "weekend_hours": weekend,
            "weekend_ratio": round((weekend / total * 100), 1) if total > 0 else 0,
        })
    data.sort(key=lambda x: x["total_hours"], reverse=True)

    total_h = sum(x["total_hours"] for x in data)
    avg = round(total_h / len(data), 1) if data else 0
    total_weekend = sum(x["weekend_hours"] for x in data)

    # 费用估算：基础时薪 × (延时1.5 + 周末2.0)
    base_rate = get_setting(db, "base_hourly_rate", "30")
    try:
        rate = float(base_rate or 30)
    except ValueError:
        rate = 30
    weekday_h = max(total_h - total_weekend, 0)
    cost_estimate = round(weekday_h * rate * 1.5 + total_weekend * rate * 2.0, 0)

    return {
        "employees": data,
        "count": len(data),
        "avg_hours": avg,
        "total_hours": round(total_h, 1),
        "total_weekend_hours": round(total_weekend, 1),
        "weekend_ratio_total": round((total_weekend / total_h * 100), 1) if total_h else 0,
        "base_rate": rate,
        "cost_estimate": cost_estimate,
        "period": period,
        "scope": scope,
        "team": team_filter,
    }


@router.get("/teams")
def list_teams(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """当前主任部门的班组列表（用于均衡图班组下拉）"""
    if user.role not in ("director", "management", "admin"):
        raise HTTPException(status_code=403, detail="无权查看")
    dept_id = user.department_id if user.role == "director" else None
    q = db.query(Employee.team).filter(Employee.team.isnot(None), Employee.team != "")
    if dept_id is not None:
        q = q.filter(Employee.department_id == dept_id)
    teams = sorted({t[0] for t in q.all()})
    return teams
