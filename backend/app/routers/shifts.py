# 排班 API
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import ShiftRecord, User, STATUS_DRAFT, STATUS_PENDING, STATUS_APPROVED
from ..schemas import ShiftRecordCreate, ShiftRecordOut, ShiftRecordUpdate
from ..auth import get_current_user

router = APIRouter(prefix="/api/shifts", tags=["排班"])


def _check_access(user: User, rec: ShiftRecord):
    """数据权限：计划员/主任仅本部门"""
    if user.role in ("planner", "director") and user.department_id != rec.department_id:
        raise HTTPException(status_code=403, detail="只能操作本部门数据")


@router.get("", response_model=list[ShiftRecordOut])
def list_shifts(
    shift_date: date = None,
    department_id: int = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """排班列表：支持按日期/部门筛选"""
    q = db.query(ShiftRecord).options(joinedload(ShiftRecord.department))
    if user.role in ("planner", "director") and user.department_id:
        q = q.filter(ShiftRecord.department_id == user.department_id)
    if shift_date:
        q = q.filter(ShiftRecord.shift_date == shift_date)
    if department_id:
        q = q.filter(ShiftRecord.department_id == department_id)
    return q.order_by(ShiftRecord.shift_date, ShiftRecord.department_id).all()


@router.post("", response_model=ShiftRecordOut)
def create_shift(
    data: ShiftRecordCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """录入中班排班"""
    if user.role in ("planner", "director") and user.department_id != data.department_id:
        raise HTTPException(status_code=403, detail="只能操作本部门数据")
    # 锁定日期禁止新增
    existing_locked = (
        db.query(ShiftRecord)
        .filter_by(shift_date=data.shift_date, department_id=data.department_id, employee_name=data.employee_name)
        .first()
    )
    if existing_locked:
        if existing_locked.locked:
            raise HTTPException(status_code=400, detail="该日期已锁定，不可重复录入")
        raise HTTPException(status_code=400, detail="该员工当天已有排班记录")
    rec = ShiftRecord(**data.model_dump(), submitter_id=user.id, status=STATUS_PENDING)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.put("/{rec_id}", response_model=ShiftRecordOut)
def update_shift(
    rec_id: int,
    data: ShiftRecordUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rec = db.get(ShiftRecord, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="排班记录不存在")
    _check_access(user, rec)
    if rec.locked:
        raise HTTPException(status_code=400, detail="该日期已锁定，不可修改")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/{rec_id}")
def delete_shift(
    rec_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rec = db.get(ShiftRecord, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="排班记录不存在")
    _check_access(user, rec)
    if rec.locked:
        raise HTTPException(status_code=400, detail="该日期已锁定，不可删除")
    db.delete(rec)
    db.commit()
    return {"ok": True}
