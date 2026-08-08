# 加班 API：提报、限额校验、车间主任审批、生产管理部发布
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import (
    OvertimeRecord,
    User,
    STATUS_PENDING,
    STATUS_APPROVED,
    STATUS_REJECTED,
    STATUS_DIRECTOR_APPROVED,
)
from ..schemas import OvertimeApprove, OvertimeCreate, OvertimeOut, OvertimeUpdate
from ..auth import get_current_user
from ..services import (
    compute_limits,
    approve_overtime,
    compute_dept_quota_exceed,
)

router = APIRouter(prefix="/api/overtime", tags=["加班"])


def _check_access(user: User, rec: OvertimeRecord):
    if user.role in ("planner", "director") and user.department_id != rec.department_id:
        raise HTTPException(status_code=403, detail="只能操作本部门数据")


@router.get("", response_model=list[OvertimeOut])
def list_overtime(
    ot_date: date = None,
    department_id: int = None,
    status: str = None,
    over_limit: bool = None,
    ot_type: str = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """加班列表：支持按日期/部门/状态/超限/类型筛选"""
    # joinedload 预加载部门，避免 N+1 查询（每行访问 r.department.name）
    q = db.query(OvertimeRecord).options(joinedload(OvertimeRecord.department))
    if user.role in ("planner", "director") and user.department_id:
        q = q.filter(OvertimeRecord.department_id == user.department_id)
    if ot_date:
        q = q.filter(OvertimeRecord.ot_date == ot_date)
    if department_id:
        q = q.filter(OvertimeRecord.department_id == department_id)
    if status:
        q = q.filter(OvertimeRecord.status == status)
    if over_limit is not None:
        q = q.filter(OvertimeRecord.over_limit == over_limit)
    if ot_type:
        q = q.filter(OvertimeRecord.ot_type == ot_type)
    return q.order_by(OvertimeRecord.ot_date, OvertimeRecord.department_id).all()


@router.post("", response_model=OvertimeOut)
def create_overtime(
    data: OvertimeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """提报加班：自动计算累计与超限状态"""
    if user.role in ("planner", "director") and user.department_id != data.department_id:
        raise HTTPException(status_code=403, detail="只能操作本部门数据")

    # 每日截止时间：超过 16:00 截止 + 15 分钟宽限后强制拦截
    from ..deadline import ensure_allowed
    ensure_allowed(db, "submit")

    existing = (
        db.query(OvertimeRecord)
        .filter_by(ot_date=data.ot_date, department_id=data.department_id, employee_name=data.employee_name)
        .first()
    )
    if existing:
        if existing.locked:
            raise HTTPException(status_code=400, detail="该日期已锁定，不可重复录入")
        raise HTTPException(status_code=400, detail="该员工当天已有加班记录，请修改")

    limits = compute_limits(db, data.employee_name, data.department_id, data.ot_date, data.hours)
    over_dept_quota = compute_dept_quota_exceed(db, data.department_id, data.ot_date)
    rec = OvertimeRecord(
        **data.model_dump(),
        half_key=limits["half_key"],
        half_total_before=limits["half_total_before"],
        over_limit=limits["over_limit"],
        over_dept_quota=over_dept_quota,
        status=STATUS_PENDING,
        submitter_id=user.id,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    # 触发跨部门联动：向被联动部门发起请求（有接受/拒绝闭环）
    try:
        from .linkage import create_linkage_requests
        create_linkage_requests(
            db, rec.ot_date, rec.ot_type, rec.department_id, user.id,
            note=f"{rec.employee_name} 提报加班 {rec.hours}h",
        )
    except Exception:
        # 联动失败不影响加班提报本身
        db.rollback()

    return rec


@router.put("/{rec_id}", response_model=OvertimeOut)
def update_overtime(
    rec_id: int,
    data: OvertimeUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rec = (
        db.query(OvertimeRecord)
        .filter(OvertimeRecord.id == rec_id)
        .with_for_update()
        .first()
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="加班记录不存在")
    _check_access(user, rec)
    if rec.locked:
        raise HTTPException(status_code=400, detail="该日期已锁定，不可修改")
    if rec.status in (STATUS_APPROVED, STATUS_REJECTED):
        raise HTTPException(status_code=400, detail="已审批的记录不可修改，需生产管理部解锁")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    # 若改了小时数，重算超限状态（M-3：编辑时排除自身已计入累计的影响）
    if "hours" in data.model_dump(exclude_unset=True):
        # 若该记录已计入累计（已审批/已发布），先扣回自身再重算
        from ..models import STATUS_PUBLISHED
        if rec.status in (STATUS_APPROVED, STATUS_PUBLISHED):
            raise HTTPException(status_code=400, detail="已计入累计的记录不可修改小时数")
        limits = compute_limits(db, rec.employee_name, rec.department_id, rec.ot_date, rec.hours)
        rec.over_limit = limits["over_limit"]
        rec.half_key = limits["half_key"]
        rec.half_total_before = limits["half_total_before"]
        rec.over_dept_quota = compute_dept_quota_exceed(db, rec.department_id, rec.ot_date)
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/{rec_id}")
def delete_overtime(
    rec_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rec = db.get(OvertimeRecord, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="加班记录不存在")
    _check_access(user, rec)
    if rec.locked:
        raise HTTPException(status_code=400, detail="该日期已锁定，不可删除")
    if rec.status in (STATUS_APPROVED, STATUS_REJECTED):
        raise HTTPException(status_code=400, detail="已审批/已驳回的记录不可删除，需生产管理部解锁")
    db.delete(rec)
    db.commit()
    return {"ok": True}


@router.post("/{rec_id}/approve", response_model=OvertimeOut)
def director_approve(
    rec_id: int,
    data: OvertimeApprove,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """分级审批：车间主任初审 / 生产管理部终审（超部门额度或超个人限额）"""
    rec = db.get(OvertimeRecord, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="加班记录不存在")
    if user.role not in ("director", "management", "admin"):
        raise HTTPException(status_code=403, detail="仅车间主任/生产管理部可审批")

    # 每日截止时间：超过 16:00 截止 + 宽限后强制拦截（管理部/管理员不受限，便于特殊处理）
    if user.role not in ("management", "admin"):
        from ..deadline import ensure_allowed
        ensure_allowed(db, "submit")

    # 角色判定：主任审批本部门；管理部/管理员审批已通过主任初审的
    if user.role == "director":
        if user.department_id != rec.department_id:
            raise HTTPException(status_code=403, detail="只能审批本部门加班")
        role = "director"
    else:
        role = "management"

    try:
        approved = approve_overtime(db, rec_id, user.id, data.approve, data.comment, role=role)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return approved


@router.get("/limits/{employee_name}")
def get_limits(
    employee_name: str,
    year: int,
    month: int,
    department_id: int = None,
    ot_date: date = None,  # 实际加班日期，用于正确计算周/日部门额度
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """查询某员工某月限额使用情况"""
    from ..services import get_monthly_total

    if department_id is None and user.department_id:
        department_id = user.department_id
    if department_id is None:
        raise HTTPException(status_code=400, detail="需指定部门")
    row = get_monthly_total(db, employee_name, department_id, year, month)
    # M-1 修复：用实际加班日期而非月初，避免周/日部门额度算错
    ref_date = ot_date if ot_date else date.today()
    over_dept_quota = compute_dept_quota_exceed(db, department_id, ref_date)
    return {
        "employee_name": employee_name,
        "year": year,
        "month": month,
        "half1_total": row.half1_total,
        "half2_total": row.half2_total,
        "month_total": row.month_total,
        "limit_half": 18,
        "limit_month": 36,
        "over_dept_quota": over_dept_quota,
    }
