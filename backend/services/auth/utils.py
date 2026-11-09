from uuid import UUID
from sqlmodel import Session, select
from .models import (
    Branch,
    DeviceType,
    EmployeeBranch,
    EmployeeRole,
    Permission,
    Role,
    RolePermission,
)


def get_user_permissions(session: Session, employee_id: UUID | str) -> list[str]:
    """
    Retrieves all distinct permission codes assigned to an employee across their roles.
    """
    emp_uuid = UUID(str(employee_id))
    employee_permissions = session.exec(
        select(Permission.code)
        .join(RolePermission, Permission.id == RolePermission.permission_id)
        .join(EmployeeRole, EmployeeRole.role_id == RolePermission.role_id)
        .where(EmployeeRole.employee_id == emp_uuid)
        .distinct()
    ).all()
    return list(employee_permissions)


def get_user_roles(session: Session, employee_id: UUID | str) -> list[str]:
    """
    Retrieves all role names assigned to an employee.
    """
    emp_uuid = UUID(str(employee_id))
    roles = session.exec(
        select(Role.name)
        .join(EmployeeRole, EmployeeRole.role_id == Role.id)
        .where(EmployeeRole.employee_id == emp_uuid)
        .distinct()
    ).all()
    return list(roles)


def get_employee_branches(session: Session, employee_id: UUID | str) -> list[Branch]:
    """
    Retrieves all branches assigned to an employee.
    """
    emp_uuid = UUID(str(employee_id))
    branches = session.exec(
        select(Branch)
        .join(EmployeeBranch, EmployeeBranch.branch_id == Branch.id)
        .where(EmployeeBranch.employee_id == emp_uuid)
        .order_by(Branch.name)
    ).all()
    return list(branches)


def get_device_permissions(device_type: DeviceType) -> list[str]:
    """
    Returns the constrained permission set appropriate for a specific device type.
    Devices never receive administrative or user-management permissions.
    """
    device_type_str = device_type.value if hasattr(device_type, "value") else str(device_type)

    if device_type_str == DeviceType.KDS.value:
        return ["kitchen:view", "kitchen:update", "kitchen:create", "catalog:view"]
    elif device_type_str == DeviceType.POS.value:
        return [
            "order:create",
            "order:view",
            "order:update",
            "catalog:view",
            "payment:create",
            "payment:view",
        ]
    elif device_type_str == DeviceType.CASHIER.value:
        return [
            "order:view",
            "order:create",
            "payment:view",
            "payment:create",
            "catalog:view",
        ]
    elif device_type_str == DeviceType.MANAGER.value:
        return [
            "order:view",
            "catalog:view",
            "kitchen:view",
            "reports:view",
            "payment:view",
            "inventory:view",
        ]
    return ["catalog:view"]
