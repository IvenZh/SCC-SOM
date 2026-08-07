# SQLAlchemy 数据模型 —— 完整表结构设计（模型优先，页面后续实现）
# 业务约束见项目根目录 需求说明.md
from datetime import date, datetime, timedelta

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base

# ---------- 常量定义（业务枚举） ----------

# 部门名称
DEPARTMENTS = ["组装", "机加工一厂二厂", "机加工三厂", "质量部", "库房"]
# 位置（工厂）
LOCATIONS = ["一厂", "二厂", "三厂"]
# 楼层
FLOORS = ["一层", "二层", "三层"]
# 班次
SHIFTS = ["正常班", "早班", "中班", "夜班"]
# 职务
POSITIONS = ["工人", "班长"]
# 组装车间班组（下拉选择）
ASSEMBLY_TEAMS = [
    "小阀1组",
    "小阀2组",
    "大阀组",
    "预组装组",
    "物料组",
    "蝶阀组",
    "Vortuna组",
    "SED/定位器组",
]

# 角色
ROLE_PLANNER = "planner"  # 车间计划员
ROLE_DIRECTOR = "director"  # 车间主任
ROLE_MANAGEMENT = "management"  # 生产管理部
ROLE_ADMIN = "admin"  # 生产管理部管理员（上帝视角）

# 加班类型
OT_TYPE_WEEKDAY = "延时加班"  # 工作日加班（通常 2 小时）
OT_TYPE_WEEKEND = "节假日加班"  # 周末/节假日加班（通常 8 小时）
OT_TYPES = [OT_TYPE_WEEKDAY, OT_TYPE_WEEKEND]

# 单据状态（审批流程）
STATUS_DRAFT = "草稿"
STATUS_PENDING = "待审批"  # 初始状态
STATUS_DIRECTOR_APPROVED = "待管理部终审"  # 车间主任已初审（超限），等待生产管理部终审
STATUS_APPROVED = "已审批"  # 审批通过，计入累计
STATUS_REJECTED = "已驳回"
STATUS_PUBLISHED = "已发布"  # 生产管理部生成清单后，该日期锁定并发布
STATUSES = [STATUS_DRAFT, STATUS_PENDING, STATUS_DIRECTOR_APPROVED, STATUS_APPROVED, STATUS_REJECTED, STATUS_PUBLISHED]

# 部门额度周期（限制加班人数）
QUOTA_PERIODS = ["day", "week", "month"]

# 限额（硬性约束）
LIMIT_HALF_MONTH = 18.0  # 上半月/下半月 ≤ 18 小时
LIMIT_MONTH = 36.0  # 当月 ≤ 36 小时


def is_first_half(day: date) -> bool:
    """判断某日属于上半月（1-15 日）还是下半月（16 日起）"""
    return day.day <= 15


def month_half_key(day: date) -> str:
    """返回月份+半月的标识，如 '2026-08-上' / '2026-08-下'"""
    return f"{day.year:04d}-{day.month:02d}-{'上' if is_first_half(day) else '下'}"


# ---------- 部门表 ----------

class Department(Base):
    """部门：组装 / 机加工一厂二厂 / 机加工三厂 / 质量部 / 库房"""
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)
    director_name = Column(String(50), nullable=True)  # 部门负责人

    employees = relationship("Employee", back_populates="department")


# ---------- 员工表 ----------

class Employee(Base):
    """员工信息：各部门自行维护"""
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    name = Column(String(50), nullable=False, index=True)
    position = Column(String(20), default="工人")  # 职务：工人/班长
    workstation = Column(String(100), nullable=True)  # 工位/机床号/设备
    team = Column(String(50), nullable=True)  # 班组（组装车间）
    factory = Column(String(20), nullable=True)  # 工厂：一厂/二厂/三厂
    floor = Column(String(20), nullable=True)  # 楼层：一层/二层/三层
    workshop = Column(String(50), nullable=True)  # 车间（根据部门自动固定）
    active = Column(Boolean, default=True)

    department = relationship("Department", back_populates="employees")

    __table_args__ = (
        UniqueConstraint("department_id", "name", name="uq_dept_employee_name"),
    )

    @property
    def department_name(self) -> str:
        return self.department.name if self.department else ""


# ---------- 用户表 ----------

class User(Base):
    """登录用户：计划员 / 车间主任 / 生产管理部 / 管理员"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    display_name = Column(String(50), nullable=True)
    role = Column(String(20), nullable=False, default=ROLE_PLANNER)
    # 所属部门：生产管理部/管理员可为空（跨部门）
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    active = Column(Boolean, default=True)

    department = relationship("Department")


# ---------- 排班记录表 ----------

class ShiftRecord(Base):
    """中班排班：事前计划班组人员班次（本身不是加班，加班小时可空）"""
    __tablename__ = "shift_records"

    id = Column(Integer, primary_key=True, index=True)
    shift_date = Column(Date, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    location = Column(String(50), nullable=True)  # 位置：一厂/二厂/三厂
    workstation = Column(String(100), nullable=True)  # 设备/机床号/工位
    employee_name = Column(String(50), nullable=False)  # 姓名
    shift = Column(String(20), nullable=False, default="中班")  # 班次
    work_content = Column(Text, nullable=True)  # 工作内容
    remark = Column(String(255), nullable=True)  # 备注
    overtime_hours = Column(Float, nullable=True, default=None)  # 本次加班小时（可空）
    # 审批/状态：排班单本身由车间主任审核
    status = Column(String(20), nullable=False, default=STATUS_PENDING)
    submitter_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    locked = Column(Boolean, default=False)  # 生产管理部生成清单后锁定

    department = relationship("Department")

    __table_args__ = (
        UniqueConstraint(
            "shift_date", "department_id", "employee_name", name="uq_shift_date_dept_emp"
        ),
    )

    @property
    def department_name(self) -> str:
        return self.department.name if self.department else ""


# ---------- 加班记录表 ----------

class OvertimeRecord(Base):
    """加班提报：经过车间主任初审、生产管理部终审之后发布正式加班计划"""
    __tablename__ = "overtime_records"

    id = Column(Integer, primary_key=True, index=True)
    ot_date = Column(Date, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    location = Column(String(50), nullable=True)
    workstation = Column(String(100), nullable=True)  # 设备/机床号/工位
    employee_name = Column(String(50), nullable=False, index=True)
    shift = Column(String(20), nullable=False, default="正常班")
    work_content = Column(Text, nullable=True)
    contract_no = Column(String(100), nullable=True)  # 合同号（选填，组装必填）
    hours = Column(Float, nullable=False, default=0.0)  # 本次加班小时
    ot_type = Column(String(20), nullable=False, default=OT_TYPE_WEEKDAY)  # 延时/节假日
    # 限额判断（按提报时计算，审批通过后计入累计）
    half_key = Column(String(20), nullable=False, index=True)  # '2026-08-上' / '2026-08-下'
    half_total_before = Column(Float, default=0.0)  # 提报时该员工当月已累计（该半月）
    over_limit = Column(Boolean, default=False)  # 是否超个人限额（超出任一限额）
    over_dept_quota = Column(Boolean, default=False)  # 是否超部门人数额度（需管理部终审）
    # 审批流
    status = Column(String(20), nullable=False, default=STATUS_PENDING)
    director_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 车间主任
    director_comment = Column(String(255), nullable=True)
    director_approved_at = Column(DateTime, nullable=True)  # 主任初审时间
    manager_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 生产管理部
    manager_comment = Column(String(255), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    submitter_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    published = Column(Boolean, default=False)  # 是否已被生产管理部生成清单发布
    locked = Column(Boolean, default=False)  # 锁定后不可修改

    department = relationship("Department")

    __table_args__ = (
        UniqueConstraint(
            "ot_date", "department_id", "employee_name", name="uq_ot_date_dept_emp"
        ),
    )

    @property
    def department_name(self) -> str:
        return self.department.name if self.department else ""


# ---------- 员工月度加班累计表（冗余，加速查询与限额校验） ----------

class EmployeeMonthlyTotal(Base):
    """员工每月累计加班：上半月/下半月/当月总/延时/节假日/记录数"""
    __tablename__ = "employee_monthly_totals"

    id = Column(Integer, primary_key=True, index=True)
    employee_name = Column(String(50), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    half1_total = Column(Float, default=0.0)  # 上半月（1-15）累计
    half2_total = Column(Float, default=0.0)  # 下半月（16-末）累计
    month_total = Column(Float, default=0.0)  # 当月总累计
    weekday_hours = Column(Float, default=0.0)  # 延时加班累计
    weekend_hours = Column(Float, default=0.0)  # 节假日加班累计
    record_count = Column(Integer, default=0)  # 记录数

    __table_args__ = (
        UniqueConstraint(
            "employee_name", "department_id", "year", "month",
            name="uq_emp_monthly",
        ),
    )


# ---------- 清单/锁定表 ----------

class PublishRecord(Base):
    """生产管理部生成的每日清单：生成即锁定该日期"""
    __tablename__ = "publish_records"

    id = Column(Integer, primary_key=True, index=True)
    publish_date = Column(Date, nullable=False, index=True)  # 清单覆盖的日期
    # 周五清单覆盖三日；周一到周四覆盖当日
    date_scope = Column(String(50), default="当日")  # 描述，如 "当日" / "当日+周末"
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String(20), default=STATUS_PUBLISHED)

    __table_args__ = (
        UniqueConstraint("publish_date", name="uq_publish_date"),
    )


# ---------- 部门人数额度表 ----------

class DepartmentQuota(Base):
    """生产管理部设置的部门加班人数额度（按天/周/月）

    department_id 为 NULL 表示「全部部门」统一额度。
    约束：某周期内加班人数（去重）不得超过 max_people。
    """
    __tablename__ = "department_quotas"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)  # NULL=全部部门
    period = Column(String(10), nullable=False, default="month")  # day/week/month
    max_people = Column(Integer, nullable=False, default=100)  # 人数上限
    enabled = Column(Boolean, default=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("department_id", "period", name="uq_quota_dept_period"),
    )


# ---------- 部门联动规则表 ----------

class LinkageRule(Base):
    """跨部门连带加班需求规则。

    例：机加工加班 → 质检需配合（from_dept=机加工, to_dept=质量部）
    由生产管理部维护，计划员提报加班时触发检查。
    """
    __tablename__ = "linkage_rules"

    id = Column(Integer, primary_key=True, index=True)
    from_dept_id = Column(Integer, ForeignKey("departments.id"), nullable=False)  # 发起方部门
    to_dept_id = Column(Integer, ForeignKey("departments.id"), nullable=False)  # 被联动部门
    note = Column(String(255), nullable=True)  # 说明，如"机加工加班需质检配合"
    enabled = Column(Boolean, default=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("from_dept_id", "to_dept_id", name="uq_linkage_rule"),
    )


# ---------- 联动请求表（接受/拒绝闭环） ----------

class LinkageRequest(Base):
    """联动请求：发起方提报加班触发 → 被联动部门收到请求 → 接受/拒绝

    status: 待处理 / 已接受 / 已拒绝 / 已关闭
    """
    __tablename__ = "linkage_requests"

    id = Column(Integer, primary_key=True, index=True)
    rule_id = Column(Integer, ForeignKey("linkage_rules.id"), nullable=True)
    ot_date = Column(Date, nullable=False, index=True)  # 加班日期
    ot_type = Column(String(20), default=OT_TYPE_WEEKDAY)
    from_dept_id = Column(Integer, ForeignKey("departments.id"), nullable=False)  # 发起方
    to_dept_id = Column(Integer, ForeignKey("departments.id"), nullable=False)  # 被联动方
    requester_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 发起计划员
    note = Column(String(255), nullable=True)  # 发起方备注，如"机加工需要质检配合X人"
    status = Column(String(20), nullable=False, default="待处理")  # 待处理/已接受/已拒绝/已关闭
    responder_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 响应人
    response_comment = Column(String(255), nullable=True)
    responded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# ---------- 系统设置表 ----------

class SystemSetting(Base):
    """系统配置（键值对），如平均基础时薪（用于加班费估算）"""
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(50), unique=True, nullable=False)
    value = Column(String(255), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ---------- 系统时间工具 ----------

def today():
    return date.today()


def get_month_halves(target_date: date):
    """返回 (上半月日期范围, 下半月日期范围) 的起止日期，用于累计计算"""
    import calendar

    first_day = target_date.replace(day=1)
    last_day = target_date.replace(day=calendar.monthrange(target_date.year, target_date.month)[1])
    half1_start = first_day
    half1_end = first_day.replace(day=15)
    half2_start = first_day.replace(day=16)
    half2_end = last_day
    return (half1_start, half1_end), (half2_start, half2_end)
