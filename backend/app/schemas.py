# Pydantic 请求/响应模型
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from .models import ROLE_PLANNER, SHIFTS


# ---------- 认证 ----------

class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- 用户 ----------

class UserOut(BaseModel):
    id: int
    username: str
    display_name: Optional[str] = None
    role: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None

    class Config:
        from_attributes = True


# ---------- 员工 ----------

class EmployeeCreate(BaseModel):
    department_id: int
    name: str
    position: str = "工人"
    workstation: Optional[str] = None
    team: Optional[str] = None
    factory: Optional[str] = None
    floor: Optional[str] = None
    workshop: Optional[str] = None
    active: bool = True


class EmployeeUpdate(BaseModel):
    position: Optional[str] = None
    workstation: Optional[str] = None
    team: Optional[str] = None
    factory: Optional[str] = None
    floor: Optional[str] = None
    workshop: Optional[str] = None
    active: Optional[bool] = None


class EmployeeOut(BaseModel):
    id: int
    department_id: int
    department_name: str
    name: str
    position: str
    workstation: Optional[str] = None
    team: Optional[str] = None
    factory: Optional[str] = None
    floor: Optional[str] = None
    workshop: Optional[str] = None
    active: bool

    class Config:
        from_attributes = True


# ---------- 排班 ----------

class ShiftRecordCreate(BaseModel):
    shift_date: date
    department_id: int
    location: Optional[str] = None
    workstation: Optional[str] = None
    employee_name: str
    shift: str = "中班"
    work_content: Optional[str] = None
    remark: Optional[str] = None
    overtime_hours: Optional[float] = None


class ShiftRecordUpdate(BaseModel):
    location: Optional[str] = None
    workstation: Optional[str] = None
    employee_name: Optional[str] = None
    shift: Optional[str] = None
    work_content: Optional[str] = None
    remark: Optional[str] = None
    overtime_hours: Optional[float] = None


class ShiftRecordOut(BaseModel):
    id: int
    shift_date: date
    department_id: int
    department_name: str
    location: Optional[str]
    workstation: Optional[str]
    employee_name: str
    shift: str
    work_content: Optional[str]
    remark: Optional[str]
    overtime_hours: Optional[float]
    status: str
    locked: bool

    class Config:
        from_attributes = True


# ---------- 加班 ----------

class OvertimeCreate(BaseModel):
    ot_date: date
    department_id: int
    location: Optional[str] = None
    workstation: Optional[str] = None
    employee_name: str
    shift: str = "正常班"
    work_content: Optional[str] = None
    contract_no: Optional[str] = None
    hours: float = Field(gt=0, le=24)
    ot_type: str = "延时加班"


class OvertimeUpdate(BaseModel):
    location: Optional[str] = None
    workstation: Optional[str] = None
    employee_name: Optional[str] = None
    shift: Optional[str] = None
    work_content: Optional[str] = None
    contract_no: Optional[str] = None
    hours: Optional[float] = None
    ot_type: Optional[str] = None


class OvertimeOut(BaseModel):
    id: int
    ot_date: date
    department_id: int
    department_name: str
    location: Optional[str]
    workstation: Optional[str]
    employee_name: str
    shift: str
    work_content: Optional[str]
    contract_no: Optional[str]
    hours: float
    ot_type: str
    half_key: str
    half_total_before: float
    over_limit: bool
    over_dept_quota: bool
    status: str
    director_comment: Optional[str]
    manager_comment: Optional[str]
    approved_at: Optional[datetime]
    published: bool
    locked: bool

    class Config:
        from_attributes = True


class OvertimeApprove(BaseModel):
    approve: bool
    comment: Optional[str] = None


# ---------- 部门人数额度 ----------

class QuotaItem(BaseModel):
    department_id: Optional[int] = None  # None=全部部门
    period: str  # day/week/month
    max_people: int = Field(gt=0)
    enabled: bool = True


class QuotaOut(BaseModel):
    id: int
    department_id: Optional[int]
    department_name: Optional[str]
    period: str
    max_people: int
    enabled: bool

    class Config:
        from_attributes = True


# ---------- 部门联动规则 ----------

class LinkageRuleCreate(BaseModel):
    from_dept_id: int
    to_dept_id: int
    note: Optional[str] = None
    enabled: bool = True


class LinkageRuleOut(BaseModel):
    id: int
    from_dept_id: int
    from_dept_name: Optional[str]
    to_dept_id: int
    to_dept_name: Optional[str]
    note: Optional[str]
    enabled: bool

    class Config:
        from_attributes = True


# ---------- 联动请求 ----------

class LinkageRequestCreate(BaseModel):
    ot_date: date
    to_dept_id: int  # 被联动部门
    ot_type: str = "延时加班"
    note: Optional[str] = None  # 联动需求说明


class LinkageRequestOut(BaseModel):
    id: int
    rule_id: Optional[int]
    ot_date: date
    ot_type: str
    from_dept_id: int
    from_dept_name: Optional[str]
    to_dept_id: int
    to_dept_name: Optional[str]
    note: Optional[str]
    status: str
    response_comment: Optional[str]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class LinkageRespond(BaseModel):
    accept: bool
    comment: Optional[str] = None


# ---------- 系统设置 ----------

class SettingItem(BaseModel):
    key: str
    value: Optional[str] = None


# ---------- 清单 ----------

class PublishRequest(BaseModel):
    date: date
    ot_type: Optional[str] = None  # 加班清单类型筛选，None=全部


class PublishOut(BaseModel):
    id: int
    publish_date: date
    date_scope: str
    created_at: Optional[datetime]
    status: str

    class Config:
        from_attributes = True


# ---------- 汇总 ----------

class MonthlySummaryRow(BaseModel):
    department_name: str
    half1_total: float = 0.0
    half2_total: float = 0.0
    month_total: float = 0.0
    weekday_hours: float = 0.0
    weekend_hours: float = 0.0
    record_count: int = 0


class PublishListView(BaseModel):
    publish_date: date
    date_scope: str
    status: str
