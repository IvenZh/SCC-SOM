# 历史回顾 API：车间主任回顾本部门过往排班/加班（仅主任/管理部/管理员）
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import (
    OvertimeRecord,
    ShiftRecord,
    User,
    OT_TYPE_WEEKEND,
)
from ..auth import get_current_user

router = APIRouter(prefix="/api/history", tags=["历史回顾"])


def _require_director_or_above(user: User):
    """仅车间主任/生产管理部/管理员可回顾历史"""
    if user.role not in ("director", "management", "admin"):
        raise HTTPException(status_code=403, detail="仅车间主任可回顾历史记录")


def _month_range(year: int, month: int):
    import calendar

    start = date(year, month, 1)
    end = date(year, month, calendar.monthrange(year, month)[1])
    return start, end


def _parse_dates(dates: str):
    """解析逗号分隔的日期列表"""
    out = []
    if dates:
        for d in dates.split(","):
            d = d.strip()
            if d:
                try:
                    out.append(date.fromisoformat(d))
                except ValueError:
                    pass
    return out


def _parse_names(names: str):
    """解析逗号分隔的姓名列表"""
    return [n.strip() for n in names.split(",") if n.strip()] if names else []


@router.get("/overtime")
def history_overtime(
    year: int,
    month: int,
    department_id: int = None,
    dates: str = None,  # 多日期筛选，逗号分隔 YYYY-MM-DD
    names: str = None,  # 多人员筛选，逗号分隔姓名
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """某月加班记录（主任限本部门，管理部/管理员可按部门筛选或看全部）

    支持 dates（多日期）、names（多人员）筛选。
    """
    _require_director_or_above(user)
    start, end = _month_range(year, month)
    q = db.query(OvertimeRecord).options(joinedload(OvertimeRecord.department)).filter(
        OvertimeRecord.ot_date >= start,
        OvertimeRecord.ot_date <= end,
    )
    # 权限过滤：主任只能看本部门
    if user.role == "director":
        if not user.department_id:
            raise HTTPException(status_code=403, detail="当前账号未绑定部门")
        q = q.filter(OvertimeRecord.department_id == user.department_id)
    elif department_id:
        q = q.filter(OvertimeRecord.department_id == department_id)

    # 多日期筛选
    date_list = _parse_dates(dates)
    if date_list:
        q = q.filter(OvertimeRecord.ot_date.in_(date_list))

    # 多人员筛选
    name_list = _parse_names(names)
    if name_list:
        q = q.filter(OvertimeRecord.employee_name.in_(name_list))

    rows = q.order_by(OvertimeRecord.ot_date, OvertimeRecord.department_id).all()
    return [
        {
            "id": r.id,
            "ot_date": r.ot_date.isoformat(),
            "department_name": r.department.name if r.department else "",
            "employee_name": r.employee_name,
            "ot_type": r.ot_type,
            "hours": r.hours,
            "location": r.location,
            "workstation": r.workstation,
            "work_content": r.work_content,
            "contract_no": r.contract_no,
            "status": r.status,
            "over_limit": r.over_limit,
        }
        for r in rows
    ]


@router.get("/shifts")
def history_shifts(
    year: int,
    month: int,
    department_id: int = None,
    dates: str = None,  # 多日期筛选，逗号分隔 YYYY-MM-DD
    names: str = None,  # 多人员筛选，逗号分隔姓名
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """某月排班记录（支持 dates/names 筛选）"""
    _require_director_or_above(user)
    start, end = _month_range(year, month)
    q = db.query(ShiftRecord).options(joinedload(ShiftRecord.department)).filter(
        ShiftRecord.shift_date >= start,
        ShiftRecord.shift_date <= end,
    )
    if user.role == "director":
        if not user.department_id:
            raise HTTPException(status_code=403, detail="当前账号未绑定部门")
        q = q.filter(ShiftRecord.department_id == user.department_id)
    elif department_id:
        q = q.filter(ShiftRecord.department_id == department_id)

    # 多日期筛选
    date_list = _parse_dates(dates)
    if date_list:
        q = q.filter(ShiftRecord.shift_date.in_(date_list))

    # 多人员筛选
    name_list = _parse_names(names)
    if name_list:
        q = q.filter(ShiftRecord.employee_name.in_(name_list))

    rows = q.order_by(ShiftRecord.shift_date, ShiftRecord.department_id).all()
    return [
        {
            "id": r.id,
            "shift_date": r.shift_date.isoformat(),
            "department_name": r.department.name if r.department else "",
            "employee_name": r.employee_name,
            "shift": r.shift,
            "location": r.location,
            "workstation": r.workstation,
            "work_content": r.work_content,
            "overtime_hours": r.overtime_hours,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/summary")
def history_summary(
    year: int,
    month: int,
    department_id: int = None,
    dates: str = None,
    names: str = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """某月历史汇总：加班人数/时长/记录数（主任本部门，管理部看全部）"""
    _require_director_or_above(user)
    start, end = _month_range(year, month)
    q = db.query(OvertimeRecord).options(joinedload(OvertimeRecord.department)).filter(
        OvertimeRecord.ot_date >= start,
        OvertimeRecord.ot_date <= end,
    )
    if user.role == "director":
        if not user.department_id:
            raise HTTPException(status_code=403, detail="当前账号未绑定部门")
        q = q.filter(OvertimeRecord.department_id == user.department_id)
    elif department_id:
        q = q.filter(OvertimeRecord.department_id == department_id)

    date_list = _parse_dates(dates)
    if date_list:
        q = q.filter(OvertimeRecord.ot_date.in_(date_list))
    name_list = _parse_names(names)
    if name_list:
        q = q.filter(OvertimeRecord.employee_name.in_(name_list))

    rows = q.all()
    people = len({r.employee_name for r in rows})
    total_hours = sum(r.hours or 0 for r in rows)
    weekend_hours = sum(r.hours or 0 for r in rows if r.ot_type == OT_TYPE_WEEKEND)
    return {
        "record_count": len(rows),
        "people": people,
        "total_hours": round(total_hours, 1),
        "weekend_hours": round(weekend_hours, 1),
        "weekday_hours": round(max(total_hours - weekend_hours, 0), 1),
    }
