from datetime import datetime, timedelta, timezone
from sqlmodel import Session, select
from ..models import Employee, EmployeeStatus, PasswordReset
from ..security.hashing import hash_password, validate_password_strength
from .invitation_service import generate_token, hash_token

PASSWORD_RESET_EXPIRES_HOURS = 1


def create_password_reset_token(session: Session, email: str) -> str | None:
    """
    Generates a password reset token for an active employee.
    Returns None if the account does not exist or is inactive (to prevent user enumeration).
    """
    norm_email = email.strip().lower()
    employee = session.exec(
        select(Employee).where(
            Employee.email == norm_email,
            Employee.status == EmployeeStatus.ACTIVE,
        )
    ).first()

    if not employee:
        return None

    now = datetime.now(timezone.utc)

    # Invalidate previous unused reset tokens for this employee
    prior_resets = session.exec(
        select(PasswordReset).where(
            PasswordReset.employee_id == employee.id,
            PasswordReset.used_at.is_(None),
        )
    ).all()

    for reset_record in prior_resets:
        reset_record.expires_at = now

    raw_token = generate_token()
    reset_entry = PasswordReset(
        employee_id=employee.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=PASSWORD_RESET_EXPIRES_HOURS),
        created_at=now,
    )
    session.add(reset_entry)
    session.commit()
    return raw_token


def confirm_password_reset(session: Session, token: str, new_password: str) -> Employee:
    """
    Validates a password reset token, checks expiration and single-use, and updates the password.
    """
    validate_password_strength(new_password)
    hashed_token = hash_token(token)

    reset_record = session.exec(
        select(PasswordReset).where(PasswordReset.token_hash == hashed_token)
    ).first()

    if not reset_record:
        raise ValueError("Invalid or expired password reset token")

    if reset_record.used_at is not None:
        raise ValueError("Password reset token has already been used")

    now = datetime.now(timezone.utc)
    if reset_record.expires_at <= now:
        raise ValueError("Password reset token has expired")

    employee = session.get(Employee, reset_record.employee_id)
    if not employee:
        raise ValueError("Employee not found")

    if employee.status != EmployeeStatus.ACTIVE:
        raise ValueError("Employee account is not active")

    employee.password_hash = hash_password(new_password)
    employee.updated_at = now
    reset_record.used_at = now

    session.add(employee)
    session.add(reset_record)
    session.commit()
    session.refresh(employee)
    return employee
