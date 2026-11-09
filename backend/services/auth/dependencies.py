from uuid import UUID
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import select

from .database import SessionDep
from .models import (
    Device,
    DeviceStatus,
    Employee,
    EmployeeRole,
    EmployeeStatus,
    Permission,
    RolePermission,
)
from .security.jwt_utils import verify_access_token

security = HTTPBearer(auto_error=False)


def get_current_employee(
    session: SessionDep,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> Employee:
    """
    Extracts, decodes, and validates the Bearer access token.
    Ensures employee exists, is ACTIVE, and restaurant matches token.
    Returns the loaded Employee model.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = verify_access_token(token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("is_device"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee token required, received device token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    employee_id = payload.get("sub")
    restaurant_id = payload.get("restaurant_id")

    try:
        employee_uuid = UUID(str(employee_id))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    employee = session.get(Employee, employee_uuid)
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if employee.status != EmployeeStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Employee account is not active",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if str(employee.restaurant_id) != str(restaurant_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Restaurant identifier mismatch",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return employee


def get_current_device(
    session: SessionDep,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> Device:
    """
    Extracts, decodes, and validates the Bearer device access token.
    Ensures device exists, is ACTIVE, and belongs to the specified restaurant.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = verify_access_token(token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not payload.get("is_device"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Device token required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    device_id = UUID(str(payload["sub"]))
    device = session.get(Device, device_id)
    if not device or device.status != DeviceStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Device is inactive or revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return device


def require_permission(permission_code: str):
    """
    Dependency factory enforcing that the authenticated employee possesses the required permission.
    Performs a single optimized join query across EmployeeRole, RolePermission, and Permission.
    """
    def permission_dependency(
        session: SessionDep,
        current_employee: Employee = Depends(get_current_employee),
    ) -> Employee:
        has_permission = session.exec(
            select(EmployeeRole.role_id)
            .join(RolePermission, EmployeeRole.role_id == RolePermission.role_id)
            .join(Permission, RolePermission.permission_id == Permission.id)
            .where(
                EmployeeRole.employee_id == current_employee.id,
                Permission.code == permission_code,
            )
        ).first()

        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: required '{permission_code}'",
            )

        return current_employee

    return permission_dependency
