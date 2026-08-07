# 跨部门联动加班 API：规则维护 + 联动请求闭环
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Department,
    LinkageRequest,
    LinkageRule,
    User,
    OvertimeRecord,
    STATUS_PENDING,
)
from ..schemas import (
    LinkageRequestCreate,
    LinkageRuleCreate,
    LinkageRuleOut,
    LinkageRequestOut,
    LinkageRespond,
)
from ..auth import get_current_user

router = APIRouter(prefix="/api/linkage", tags=["跨部门联动"])

# 被发起方已提交加班计划时，联动请求自动拒绝的提示
AUTO_REJECT_MESSAGE = "宝子，这次不赶趟了，下次早点提啊！"


def _require_management(user: User):
    if user.role not in ("management", "admin"):
        raise HTTPException(status_code=403, detail="仅生产管理部可操作")


def _dept_name(db, dept_id):
    d = db.get(Department, dept_id)
    return d.name if d else None


def _recipient_has_submitted(db: Session, to_dept_id: int, ot_date: date) -> bool:
    """被发起方部门在该日期是否已有提交的加班记录（非草稿/非驳回）"""
    return (
        db.query(OvertimeRecord)
        .filter(
            OvertimeRecord.department_id == to_dept_id,
            OvertimeRecord.ot_date == ot_date,
            OvertimeRecord.status.notin_(["已驳回", "草稿"]),
        )
        .first()
        is not None
    )


# ---------- 联动规则维护（生产管理部） ----------

@router.get("/rules", response_model=list[LinkageRuleOut])
def list_rules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_management(user)
    rows = db.query(LinkageRule).all()
    return [
        LinkageRuleOut(
            id=r.id, from_dept_id=r.from_dept_id, from_dept_name=_dept_name(db, r.from_dept_id),
            to_dept_id=r.to_dept_id, to_dept_name=_dept_name(db, r.to_dept_id),
            note=r.note, enabled=r.enabled,
        )
        for r in rows
    ]


@router.post("/rules", response_model=LinkageRuleOut)
def create_rule(
    data: LinkageRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_management(user)
    if data.from_dept_id == data.to_dept_id:
        raise HTTPException(status_code=400, detail="发起方与被联动方不能相同")
    existing = db.query(LinkageRule).filter_by(
        from_dept_id=data.from_dept_id, to_dept_id=data.to_dept_id
    ).first()
    if existing:
        existing.note = data.note
        existing.enabled = data.enabled
        db.commit()
        db.refresh(existing)
        r = existing
    else:
        r = LinkageRule(**data.model_dump(), created_by=user.id)
        db.add(r)
        db.commit()
        db.refresh(r)
    return LinkageRuleOut(
        id=r.id, from_dept_id=r.from_dept_id, from_dept_name=_dept_name(db, r.from_dept_id),
        to_dept_id=r.to_dept_id, to_dept_name=_dept_name(db, r.to_dept_id),
        note=r.note, enabled=r.enabled,
    )


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_management(user)
    r = db.get(LinkageRule, rule_id)
    if r is None:
        raise HTTPException(status_code=404, detail="规则不存在")
    db.delete(r)
    db.commit()
    return {"ok": True}


# ---------- 联动请求闭环 ----------

@router.get("/requests", response_model=list[LinkageRequestOut])
def list_requests(
    status: str = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """联动请求列表：计划员/主任看本部门相关的；管理部看全部"""
    q = db.query(LinkageRequest)
    if user.role in ("planner", "director") and user.department_id:
        q = q.filter(
            (LinkageRequest.from_dept_id == user.department_id)
            | (LinkageRequest.to_dept_id == user.department_id)
        )
    if status:
        q = q.filter(LinkageRequest.status == status)
    rows = q.order_by(LinkageRequest.created_at.desc()).all()
    return [
        LinkageRequestOut(
            id=r.id, rule_id=r.rule_id, ot_date=r.ot_date, ot_type=r.ot_type,
            from_dept_id=r.from_dept_id, from_dept_name=_dept_name(db, r.from_dept_id),
            to_dept_id=r.to_dept_id, to_dept_name=_dept_name(db, r.to_dept_id),
            note=r.note, status=r.status, response_comment=r.response_comment,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/requests", response_model=LinkageRequestOut)
def create_request(
    data: LinkageRequestCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """计划员/主任手动发起联动加班请求（不依赖规则自动触发）"""
    if user.role not in ("planner", "director", "management", "admin"):
        raise HTTPException(status_code=403, detail="无权发起联动请求")

    # 每日截止时间：超过 15:00 联动发起截止 + 宽限后强制拦截（管理部/管理员不受限）
    if user.role not in ("management", "admin"):
        from ..deadline import ensure_allowed
        ensure_allowed(db, "linkage")

    if not user.department_id and user.role in ("planner", "director"):
        raise HTTPException(status_code=400, detail="当前账号未绑定部门，无法发起联动")
    from_dept_id = user.department_id or 0
    if user.role in ("management", "admin"):
        # 管理部需指定发起部门（body 无此字段，默认用被联动部门的反向？此处要求管理部从页面传入 from_dept）
        if not data.to_dept_id:
            raise HTTPException(status_code=400, detail="请选择被联动部门")
        # 管理部手动发起时，用其绑定的部门，若无绑定则取被联动部门之外的第一个部门
        if not from_dept_id:
            first = db.query(Department).order_by(Department.id).first()
            from_dept_id = first.id if first else 0
    # 时效校验：被发起方该日期已有提交的加班计划 → 自动拒绝
    if _recipient_has_submitted(db, data.to_dept_id, data.ot_date):
        status = "已拒绝"
        response_comment = AUTO_REJECT_MESSAGE
        responded_at = datetime.utcnow()
    else:
        status = "待处理"
        response_comment = None
        responded_at = None
    r = LinkageRequest(
        ot_date=data.ot_date,
        ot_type=data.ot_type,
        from_dept_id=from_dept_id,
        to_dept_id=data.to_dept_id,
        requester_id=user.id,
        note=data.note,
        status=status,
        response_comment=response_comment,
        responded_at=responded_at,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return LinkageRequestOut(
        id=r.id, rule_id=r.rule_id, ot_date=r.ot_date, ot_type=r.ot_type,
        from_dept_id=r.from_dept_id, from_dept_name=_dept_name(db, r.from_dept_id),
        to_dept_id=r.to_dept_id, to_dept_name=_dept_name(db, r.to_dept_id),
        note=r.note, status=r.status, response_comment=r.response_comment,
        created_at=r.created_at,
    )


@router.post("/requests/{req_id}/respond", response_model=LinkageRequestOut)
def respond_request(
    req_id: int,
    data: LinkageRespond,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """被联动部门接受/拒绝联动请求（有反馈闭环）"""
    r = db.get(LinkageRequest, req_id)
    if r is None:
        raise HTTPException(status_code=404, detail="请求不存在")
    # 权限：被联动部门 或 管理部 可响应
    if user.role in ("planner", "director"):
        if user.department_id != r.to_dept_id:
            raise HTTPException(status_code=403, detail="只有被联动部门可响应")
    if r.status != "待处理":
        raise HTTPException(status_code=400, detail="该请求已处理")
    r.status = "已接受" if data.accept else "已拒绝"
    r.responder_id = user.id
    r.response_comment = data.comment
    r.responded_at = datetime.utcnow()
    db.commit()
    db.refresh(r)
    return LinkageRequestOut(
        id=r.id, rule_id=r.rule_id, ot_date=r.ot_date, ot_type=r.ot_type,
        from_dept_id=r.from_dept_id, from_dept_name=_dept_name(db, r.from_dept_id),
        to_dept_id=r.to_dept_id, to_dept_name=_dept_name(db, r.to_dept_id),
        note=r.note, status=r.status, response_comment=r.response_comment,
        created_at=r.created_at,
    )


# ---------- 联动触发（供加班提报调用） ----------

def create_linkage_requests(db: Session, ot_date: date, ot_type: str, from_dept_id: int, requester_id: int, note: str = None) -> int:
    """提报加班后，检查该部门的联动规则，向被联动部门发起请求。

    若被联动部门该日期已有提交的加班计划，则请求自动拒绝（不赶趟了）。
    返回创建的请求数。
    """
    rules = (
        db.query(LinkageRule)
        .filter(LinkageRule.from_dept_id == from_dept_id, LinkageRule.enabled == True)  # noqa: E712
        .all()
    )
    count = 0
    for rule in rules:
        existing = (
            db.query(LinkageRequest)
            .filter_by(
                rule_id=rule.id, ot_date=ot_date, from_dept_id=from_dept_id,
                to_dept_id=rule.to_dept_id, status="待处理",
            )
            .first()
        )
        if existing:
            continue
        # 时效校验：被联动方已提交加班 → 自动拒绝
        if _recipient_has_submitted(db, rule.to_dept_id, ot_date):
            status = "已拒绝"
            response_comment = AUTO_REJECT_MESSAGE
        else:
            status = "待处理"
            response_comment = None
        db.add(LinkageRequest(
            rule_id=rule.id, ot_date=ot_date, ot_type=ot_type,
            from_dept_id=from_dept_id, to_dept_id=rule.to_dept_id,
            requester_id=requester_id, note=note or rule.note,
            status=status, response_comment=response_comment,
        ))
        count += 1
    db.commit()
    return count
