from sqlmodel import Session, select
from .models import Employee, EmployeeStatus
from .schemas import LoginRequest, TokenResponse
from .security.hashing import verify_dummy_password, verify_password
from .security.jwt_utils import create_access_token, create_refresh_token


def login_employee(session: Session, login_data: LoginRequest) -> TokenResponse:
    """
    Authenticates employee credentials with timing-attack mitigation and status checks.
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

    access_token = create_access_token(
        session=session,
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
    )
    refresh_token = create_refresh_token(
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
    )

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)
