# 部门与员工 API
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Department, Employee, User
from ..schemas import (
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
)
from ..auth import get_current_user

router = APIRouter(prefix="/api", tags=["员工"])


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    """部门列表"""
    return [{"id": d.id, "name": d.name, "director_name": d.director_name}
            for d in db.query(Department).order_by(Department.id).all()]


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(
    department_id: int = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """员工列表：计划员/车间主任仅本部门；生产管理部/管理员全量"""
    q = db.query(Employee)
    if user.role in ("planner", "director") and user.department_id:
        q = q.filter(Employee.department_id == user.department_id)
    elif department_id:
        q = q.filter(Employee.department_id == department_id)
    q = q.order_by(Employee.department_id, Employee.name)
    return q.all()


@router.post("/employees", response_model=EmployeeOut)
def create_employee(
    data: EmployeeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """新增员工（计划员/主任可维护本部门）"""
    if user.role in ("planner", "director"):
        if user.department_id != data.department_id:
            raise HTTPException(status_code=403, detail="只能维护本部门员工")
    existing = (
        db.query(Employee)
        .filter_by(department_id=data.department_id, name=data.name)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="该员工已存在")
    emp = Employee(**data.model_dump())
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


@router.put("/employees/{emp_id}", response_model=EmployeeOut)
def update_employee(
    emp_id: int,
    data: EmployeeUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    emp = db.get(Employee, emp_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="员工不存在")
    if user.role in ("planner", "director") and user.department_id != emp.department_id:
        raise HTTPException(status_code=403, detail="只能维护本部门员工")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(emp, k, v)
    db.commit()
    db.refresh(emp)
    return emp


@router.delete("/employees/{emp_id}")
def delete_employee(
    emp_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    emp = db.get(Employee, emp_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="员工不存在")
    if user.role in ("planner", "director") and user.department_id != emp.department_id:
        raise HTTPException(status_code=403, detail="只能维护本部门员工")
    db.delete(emp)
    db.commit()
    return {"ok": True}
