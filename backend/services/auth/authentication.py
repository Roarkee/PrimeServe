from uuid import UUID
from sqlmodel import Session, select
from .models import Branch, BranchStatus, Device, DeviceStatus, Employee, EmployeeStatus
from .schemas import LoginRequest, TokenResponse
from .security.hashing import verify_dummy_password, verify_password
from .security.jwt_utils import create_access_token, create_refresh_token
from .utils import get_employee_branches


def login_employee(
    session: Session,
    login_data: LoginRequest,
    device_header_id: str | None = None,
    device_header_identifier: str | None = None,
) -> TokenResponse:
    """
    Authenticates employee credentials with timing-attack mitigation and status checks.
    When a fixed terminal device is specified (via body or header), enforces device validation
    and guarantees the employee is assigned to that terminal's branch, locking the session to it.
    """
    email = login_data.email.strip().lower()
    employee = session.exec(select(Employee).where(Employee.email == email)).first()

    if not employee:
        # Mitigate timing discrepancy for non-existent users
        verify_dummy_password(login_data.password)
        raise ValueError("Invalid email or password")

    if not employee.password_hash:
        # Account not yet activated; prevent account enumeration by verifying dummy password
        verify_dummy_password(login_data.password)
        raise ValueError("Invalid email or password")

    if not verify_password(login_data.password, employee.password_hash):
        raise ValueError("Invalid email or password")

    if employee.status == EmployeeStatus.SUSPENDED:
        raise ValueError("This account has been suspended. Please contact your administrator")

    if employee.status != EmployeeStatus.ACTIVE:
        raise ValueError("This account is inactive. Please contact your administrator")

    target_branch_id = None
    device_id = None
    device_type = None

    dev_id_raw = login_data.device_id
    if not dev_id_raw and device_header_id:
        try:
            dev_id_raw = UUID(device_header_id.strip())
        except (ValueError, TypeError):
            dev_id_raw = None

    dev_ident = login_data.device_identifier or device_header_identifier

    if dev_id_raw or dev_ident:
        device = None
        if dev_id_raw:
            device = session.exec(select(Device).where(Device.id == dev_id_raw)).first()
        elif dev_ident:
            device = session.exec(
                select(Device).where(Device.device_identifier == dev_ident.strip())
            ).first()

        if not device or device.restaurant_id != employee.restaurant_id:
            raise ValueError("Terminal device not found for this restaurant")

        if device.status != DeviceStatus.ACTIVE:
            raise ValueError("Terminal device is not active")

        if not device.branch_id:
            raise ValueError("Terminal device is not assigned to a branch")

        branch = session.exec(
            select(Branch).where(
                Branch.id == device.branch_id,
                Branch.restaurant_id == employee.restaurant_id,
            )
        ).first()
        if not branch or branch.status != BranchStatus.ACTIVE:
            raise ValueError("The branch assigned to this terminal is inactive")

        # Crucial check: Is this employee authorized for this branch?
        emp_branches = get_employee_branches(session, employee.id)
        authorized_branch_ids = {b.id for b in emp_branches}

        if device.branch_id not in authorized_branch_ids:
            raise PermissionError(
                f"Access denied: employee is not authorized to work at terminal branch '{branch.name}'"
            )

        target_branch_id = device.branch_id
        device_id = device.id
        device_type = device.device_type.value

    access_token = create_access_token(
        session=session,
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
        target_branch_id=target_branch_id,
        device_id=device_id,
        device_type=device_type,
    )
    refresh_token = create_refresh_token(
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
    )

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)
