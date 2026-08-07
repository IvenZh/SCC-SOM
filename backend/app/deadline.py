# 每日截止时间与宽限/拦截逻辑
# 约定：
#   linkage_deadline（联动发起截止，默认 15:00）
#   submit_deadline  （审核/提交截止，默认 16:00）
# 超过截止时间进入 15 分钟宽限期（前端提示+倒计时），宽限期结束后强制拦截。
from datetime import datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .routers.settings import get_setting

GRACE_MINUTES = 15  # 宽限 15 分钟

# 操作类型 -> 对应的截止时间设置 key
DEADLINE_KEYS = {
    "linkage": "linkage_deadline",  # 发起联动
    "submit": "submit_deadline",    # 加班提报 / 审核提交
}

DEFAULTS = {
    "linkage_deadline": "15:00",
    "submit_deadline": "16:00",
}


def _parse_time_str(s: str) -> time:
    """解析 'HH:MM'，非法则返回默认"""
    try:
        hh, mm = s.split(":")
        return time(int(hh), int(mm))
    except Exception:
        return time(15, 0)  # 默认 15:00


def get_deadline(db: Session, key: str) -> time:
    val = get_setting(db, key, DEFAULTS.get(key, "15:00"))
    return _parse_time_str(str(val))


def deadline_status(db: Session, op: str, now: datetime = None):
    """返回某操作类型的截止状态。

    op: 'linkage' / 'submit'
    返回:
      deadline      截止时间字符串
      past          是否已过截止时间
      blocked       是否已强制拦截（截止 + 宽限期后）
      grace_seconds 宽限剩余秒数（>0 表示在宽限期内）
      message       提示文案
    """
    now = now or datetime.now()
    key = DEADLINE_KEYS[op]
    deadline_t = get_deadline(db, key)
    deadline_dt = datetime.combine(now.date(), deadline_t)
    block_dt = deadline_dt + timedelta(minutes=GRACE_MINUTES)

    grace_seconds = 0
    if now < deadline_dt:
        # 未到截止，不用宽限
        past = False
        blocked = False
    elif now < block_dt:
        past = True
        blocked = False
        grace_seconds = int((block_dt - now).total_seconds())
    else:
        past = True
        blocked = True

    label = "联动发起" if op == "linkage" else "审核/提交"
    if not past:
        message = f"{label}截止时间：{deadline_t.strftime('%H:%M')}，请及时发起。"
    elif not blocked:
        message = f"已过 {label}截止时间（{deadline_t.strftime('%H:%M')}），宽限 {GRACE_MINUTES} 分钟内可继续，倒计时 {grace_seconds // 60} 分 {grace_seconds % 60} 秒后强制拦截。"
    else:
        message = f"已超过 {label}截止时间（{deadline_t.strftime('%H:%M')}）宽限期，操作已被系统拦截。如需调整请与生产管理部联系。"

    return {
        "deadline": deadline_t.strftime("%H:%M"),
        "past": past,
        "blocked": blocked,
        "grace_seconds": grace_seconds,
        "message": message,
        "server_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "grace_minutes": GRACE_MINUTES,
    }


def ensure_allowed(db: Session, op: str):
    """若已强制拦截，抛出 HTTPException（供 API 调用）"""
    st = deadline_status(db, op)
    if st["blocked"]:
        raise HTTPException(status_code=403, detail=st["message"])
    return st
