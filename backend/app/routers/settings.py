# 系统设置 API（如基础时薪，用于加班费估算）
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import SystemSetting, User
from ..schemas import SettingItem
from ..auth import get_current_user

router = APIRouter(prefix="/api/settings", tags=["系统设置"])


def _require_management(user: User):
    if user.role not in ("management", "admin"):
        raise HTTPException(status_code=403, detail="仅生产管理部可操作")


@router.get("")
def list_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """系统设置列表（管理部可读）"""
    rows = db.query(SystemSetting).all()
    return {r.key: r.value for r in rows}


@router.get("/deadline")
def get_deadlines(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """查询每日截止时间状态（所有登录用户可用，供首页提示）"""
    from ..deadline import deadline_status

    return {
        "linkage": deadline_status(db, "linkage"),
        "submit": deadline_status(db, "submit"),
    }


@router.put("/{key}")
def set_setting(key: str, data: SettingItem, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """更新系统设置（管理部）"""
    _require_management(user)
    row = db.query(SystemSetting).filter_by(key=key).first()
    if row is None:
        row = SystemSetting(key=key)
        db.add(row)
    row.value = data.value
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return {"key": row.key, "value": row.value}


def get_setting(db: Session, key: str, default=None):
    """读取设置值（供其他模块调用）"""
    row = db.query(SystemSetting).filter_by(key=key).first()
    return row.value if row and row.value is not None else default
