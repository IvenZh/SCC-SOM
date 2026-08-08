# 加班业务核心逻辑：限额校验、部门人数额度、分级审批、累计计算、清单生成
from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models
from .models import (
    LIMIT_HALF_MONTH,
    LIMIT_MONTH,
    STATUS_APPROVED,
    STATUS_DIRECTOR_APPROVED,
    STATUS_DRAFT,
    STATUS_PENDING,
    STATUS_PUBLISHED,
    STATUS_REJECTED,
    OvertimeRecord,
    EmployeeMonthlyTotal,
    DepartmentQuota,
)

# 计入员工月度累计的状态（审批通过后才计入累计，符合业务规范）
ACCRUED_STATUSES = [STATUS_APPROVED, STATUS_PUBLISHED]
# 占用部门人数额度的状态（待审批/待终审也占名额，驳回/草稿释放）
OCCUPY_QUOTA_EXCLUDED = [STATUS_REJECTED, STATUS_DRAFT]


def get_monthly_total(db: Session, employee_name: str, department_id: int, year: int, month: int) -> EmployeeMonthlyTotal:
    """获取员工某月累计；不存在则创建"""
    row = (
        db.query(EmployeeMonthlyTotal)
        .filter_by(employee_name=employee_name, department_id=department_id, year=year, month=month)
        .first()
    )
    if row is None:
        row = EmployeeMonthlyTotal(
            employee_name=employee_name, department_id=department_id, year=year, month=month
        )
        db.add(row)
        db.flush()  # 触发默认值并落库，保证后续可查询
    return row


def recalc_monthly_total(db: Session, employee_name: str, department_id: int, year: int, month: int) -> EmployeeMonthlyTotal:
    """根据已审批的加班记录重算某员工某月累计"""
    total = get_monthly_total(db, employee_name, department_id, year, month)

    total_hours = (
        db.query(func.coalesce(func.sum(OvertimeRecord.hours), 0.0))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_date >= date(year, month, 1),
            OvertimeRecord.ot_date <= _last_day(year, month),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )
    half1_hours = (
        db.query(func.coalesce(func.sum(OvertimeRecord.hours), 0.0))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_date >= date(year, month, 1),
            OvertimeRecord.ot_date <= date(year, month, 15),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )
    half2_hours = (
        db.query(func.coalesce(func.sum(OvertimeRecord.hours), 0.0))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_date >= date(year, month, 16),
            OvertimeRecord.ot_date <= _last_day(year, month),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )
    weekday_hours = (
        db.query(func.coalesce(func.sum(OvertimeRecord.hours), 0.0))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_type == "延时加班",
            OvertimeRecord.ot_date >= date(year, month, 1),
            OvertimeRecord.ot_date <= _last_day(year, month),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )
    weekend_hours = (
        db.query(func.coalesce(func.sum(OvertimeRecord.hours), 0.0))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_type == "节假日加班",
            OvertimeRecord.ot_date >= date(year, month, 1),
            OvertimeRecord.ot_date <= _last_day(year, month),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )
    record_count = (
        db.query(func.count(OvertimeRecord.id))
        .filter(
            OvertimeRecord.employee_name == employee_name,
            OvertimeRecord.department_id == department_id,
            OvertimeRecord.ot_date >= date(year, month, 1),
            OvertimeRecord.ot_date <= _last_day(year, month),
            OvertimeRecord.status.in_(ACCRUED_STATUSES),
        )
        .scalar()
    )

    total.half1_total = half1_hours or 0.0
    total.half2_total = half2_hours or 0.0
    total.month_total = total_hours or 0.0
    total.weekday_hours = weekday_hours or 0.0
    total.weekend_hours = weekend_hours or 0.0
    total.record_count = record_count or 0
    db.add(total)
    return total


def _last_day(year: int, month: int) -> date:
    import calendar

    return date(year, month, calendar.monthrange(year, month)[1])


# ---------- 个人限额 ----------

def compute_limits(db: Session, employee_name: str, department_id: int, ot_date: date, hours: float):
    """计算提报该条加班后的个人累计与超限状态。

    返回 dict:
      half_key, half_total_before, half_total_after, month_total_after, over_limit
    """
    year, month = ot_date.year, ot_date.month
    row = get_monthly_total(db, employee_name, department_id, year, month)

    if ot_date.day <= 15:
        half_total_before = row.half1_total
        half_key = f"{year:04d}-{month:02d}-上"
    else:
        half_total_before = row.half2_total
        half_key = f"{year:04d}-{month:02d}-下"

    half_total_after = half_total_before + hours
    month_total_after = row.month_total + hours

    over_limit = (
        half_total_after > LIMIT_HALF_MONTH or month_total_after > LIMIT_MONTH
    )

    return {
        "half_key": half_key,
        "half_total_before": round(half_total_before, 2),
        "half_total_after": round(half_total_after, 2),
        "month_total_after": round(month_total_after, 2),
        "over_limit": over_limit,
    }


# ---------- 部门人数额度 ----------

def _period_range(ot_date: date, period: str):
    """返回某周期起止日期"""
    import calendar

    if period == "day":
        return ot_date, ot_date
    if period == "week":
        # 周一开始
        start = ot_date - timedelta(days=ot_date.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        start = ot_date.replace(day=1)
        end = ot_date.replace(day=calendar.monthrange(ot_date.year, ot_date.month)[1])
        return start, end
    return ot_date, ot_date


def count_people_in_period(db: Session, department_id: int, ot_date: date, period: str, statuses=None) -> int:
    """某部门在某周期内已参与加班的人数（去重）。

    默认统计所有「非驳回、非草稿」的记录——待审批/初审中的记录也占用人数额度
    （这些人已计划加班），驳回的记录释放名额。
    """
    start, end = _period_range(ot_date, period)
    q = db.query(func.count(func.distinct(OvertimeRecord.employee_name))).filter(
        OvertimeRecord.department_id == department_id,
        OvertimeRecord.ot_date >= start,
        OvertimeRecord.ot_date <= end,
    )
    if statuses:
        q = q.filter(OvertimeRecord.status.in_(statuses))
    else:
        q = q.filter(
            OvertimeRecord.status.notin_(OCCUPY_QUOTA_EXCLUDED)
        )
    return q.scalar() or 0


def get_effective_quota(db: Session, department_id: int, ot_date: date, period: str) -> DepartmentQuota:
    """取生效额度：优先部门专属，无则取「全部部门」通用额度"""
    q = (
        db.query(DepartmentQuota)
        .filter(DepartmentQuota.period == period, DepartmentQuota.enabled == True)  # noqa: E712
        .order_by(DepartmentQuota.department_id.isnot(None).desc(), DepartmentQuota.id.asc())
    )
    # 先查本部门
    dept_q = db.query(DepartmentQuota).filter_by(
        department_id=department_id, period=period, enabled=True
    ).first()
    if dept_q:
        return dept_q
    # 再查全部门通用
    return db.query(DepartmentQuota).filter_by(
        department_id=None, period=period, enabled=True
    ).first()


def compute_dept_quota_exceed(db: Session, department_id: int, ot_date: date) -> bool:
    """检查提报该部门该日加班是否会超出「日/周/月」任一人数额度。

    逻辑：把本次计入（+1 人次）后，若任一周期人数 > 上限则视为超部门额度。
    """
    periods = ["day", "week", "month"]
    for period in periods:
        quota = get_effective_quota(db, department_id, ot_date, period)
        if quota is None:
            continue
        current = count_people_in_period(db, department_id, ot_date, period)
        if current + 1 > quota.max_people:
            return True
    return False


# ---------- 分级审批 ----------

def approve_overtime(db: Session, record_id: int, approver_id: int, approve: bool, comment: str = None, role: str = "director"):
    """分级审批：
    - 未超任何限额：车间主任审批通过即终审（status=已审批，计入累计）
    - 超限（个人 or 部门）：车间主任初审 → 待管理部终审；生产管理部终审通过才计入累计
    """
    # 行锁防并发：同一记录被并发审批时，后到者等待前一个事务提交
    rec = (
        db.query(OvertimeRecord)
        .filter(OvertimeRecord.id == record_id)
        .with_for_update()
        .first()
    )
    if rec is None:
        raise ValueError("记录不存在")

    # 车间主任审批
    if role == "director":
        if rec.status not in (STATUS_PENDING, STATUS_DIRECTOR_APPROVED):
            raise ValueError(f"记录状态为 {rec.status}，不可审批")
        if not approve:
            rec.status = STATUS_REJECTED
            rec.director_id = approver_id
            rec.director_comment = comment
            db.add(rec)
            db.commit()
            return rec
        rec.director_id = approver_id
        rec.director_comment = comment
        rec.director_approved_at = datetime.utcnow()
        if rec.over_limit or rec.over_dept_quota:
            # 超限：主任初审通过，转管理部终审
            rec.status = STATUS_DIRECTOR_APPROVED
            db.add(rec)
            db.commit()
            return rec
        # 未超限：主任直接终审
        rec.status = STATUS_APPROVED
        rec.approved_at = datetime.utcnow()
        db.flush()
        recalc_monthly_total(db, rec.employee_name, rec.department_id, rec.ot_date.year, rec.ot_date.month)
        db.add(rec)
        db.commit()
        return rec

    # 生产管理部终审
    if role == "management":
        if rec.status != STATUS_DIRECTOR_APPROVED:
            raise ValueError(f"记录状态为 {rec.status}，无需管理部终审")
        if not approve:
            rec.status = STATUS_REJECTED
            rec.manager_id = approver_id
            rec.manager_comment = comment
            db.add(rec)
            db.commit()
            return rec
        rec.manager_id = approver_id
        rec.manager_comment = comment
        rec.status = STATUS_APPROVED
        rec.approved_at = datetime.utcnow()
        db.flush()
        recalc_monthly_total(db, rec.employee_name, rec.department_id, rec.ot_date.year, rec.ot_date.month)
        db.add(rec)
        db.commit()
        return rec

    raise ValueError("未知审批角色")


# ---------- 清单生成与锁定 ----------

def publish_daily(db: Session, publish_date: date, ot_type: str = None):
    """生产管理部生成清单：锁定该日期所有记录"""
    q = db.query(OvertimeRecord).filter(OvertimeRecord.ot_date == publish_date)
    if ot_type:
        q = q.filter(OvertimeRecord.ot_type == ot_type)
    recs = q.all()
    for r in recs:
        r.locked = True
        r.published = True
        if r.status == STATUS_DRAFT:
            r.status = STATUS_PENDING
    # 排班记录锁定
    from .models import ShiftRecord

    shifts = db.query(ShiftRecord).filter(ShiftRecord.shift_date == publish_date).all()
    for s in shifts:
        s.locked = True
        if s.status == STATUS_DRAFT:
            s.status = STATUS_PENDING

    # 生成发布记录
    rec = (
        db.query(models.PublishRecord)
        .filter(models.PublishRecord.publish_date == publish_date)
        .first()
    )
    if rec is None:
        rec = models.PublishRecord(publish_date=publish_date, status=STATUS_PUBLISHED)
        db.add(rec)
    rec.status = STATUS_PUBLISHED
    # 周五覆盖三日，其余当日
    rec.date_scope = "当日+周末" if publish_date.weekday() == 4 else "当日"

    db.commit()
    return rec
