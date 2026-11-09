from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from uuid import UUID
from sqlmodel import Session, select
from ..models import (
    Employee,
    EmployeeInvitation,
    EmployeeRole,
    EmployeeStatus,
    Restaurant,
    Role,
)
from ..security.hashing import hash_password, validate_password_strength

INVITATION_EXPIRES_HOURS = 48


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_employee_invitation(
    session: Session | None = None,
    employee: Employee | None = None,
    current_employee: Employee | None = None,
    *args,
    **kwargs,
) -> str:
    """
    Creates an invitation token for an employee, invalidating previous unused invitations.
    Accepts flexible keyword or positional signatures.
    """
    if isinstance(session, Employee):
        emp = session
        sess = employee
        curr = current_employee
    else:
        emp = employee or kwargs.get("employee")
        sess = session or kwargs.get("session")
        curr = current_employee or kwargs.get("current_employee")

    if emp is None or sess is None or curr is None:
        raise ValueError("session, employee, and current_employee are required")

    now = datetime.now(timezone.utc)

    # Invalidate all prior unaccepted, unrevoked invitations for this employee
    prior_invitations = sess.exec(
        select(EmployeeInvitation).where(
            EmployeeInvitation.employee_id == emp.id,
            EmployeeInvitation.accepted_at.is_(None),
            EmployeeInvitation.revoked_at.is_(None),
        )
    ).all()

    for inv in prior_invitations:
        inv.expires_at = now

    raw_token = generate_token()
    invitation = EmployeeInvitation(
        employee_id=emp.id,
        email=emp.email,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=INVITATION_EXPIRES_HOURS),
        created_at=now,
        created_by=curr.id,
    )
    sess.add(invitation)
    return raw_token


def list_restaurant_invitations(session: Session, restaurant_id: UUID) -> list[dict]:
    """
    Lists all invitations for the restaurant, including pending, accepted, expired, and revoked.
    """
    now = datetime.now(timezone.utc)
    invitations = session.exec(
        select(EmployeeInvitation, Employee, Role.name)
        .join(Employee, EmployeeInvitation.employee_id == Employee.id)
        .outerjoin(EmployeeRole, EmployeeRole.employee_id == Employee.id)
        .outerjoin(Role, Role.id == EmployeeRole.role_id)
        .where(Employee.restaurant_id == restaurant_id)
        .order_by(EmployeeInvitation.created_at.desc())
    ).all()

    result = []
    for inv, emp, role_name in invitations:
        if inv.accepted_at is not None:
            status = "accepted"
        elif inv.revoked_at is not None:
            status = "revoked"
        elif inv.expires_at <= now:
            status = "expired"
        else:
            status = "pending"

        result.append({
            "id": inv.id,
            "employee_id": inv.employee_id,
            "email": inv.email,
            "first_name": emp.first_name,
            "last_name": emp.last_name,
            "role_name": role_name,
            "expires_at": inv.expires_at,
            "accepted_at": inv.accepted_at,
            "revoked_at": inv.revoked_at,
            "created_at": inv.created_at,
            "status": status,
        })
    return result


def resend_invitation(
    session: Session,
    invitation_id: UUID,
    restaurant_id: UUID,
    current_employee: Employee,
) -> tuple[EmployeeInvitation, str]:
    """
    Resends an invitation: expires the old token and creates a fresh 48-hour invitation token.
    """
    inv = session.exec(
        select(EmployeeInvitation)
        .join(Employee, EmployeeInvitation.employee_id == Employee.id)
        .where(
            EmployeeInvitation.id == invitation_id,
            Employee.restaurant_id == restaurant_id,
        )
    ).first()

    if not inv:
        raise ValueError("Invitation not found")

    if inv.accepted_at is not None:
        raise ValueError("Cannot resend an already accepted invitation")

    now = datetime.now(timezone.utc)
    inv.expires_at = now

    raw_token = generate_token()
    new_inv = EmployeeInvitation(
        employee_id=inv.employee_id,
        email=inv.email,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=INVITATION_EXPIRES_HOURS),
        created_at=now,
        created_by=current_employee.id,
    )
    session.add(new_inv)
    session.commit()
    session.refresh(new_inv)
    return new_inv, raw_token


def revoke_invitation(
    session: Session,
    invitation_id: UUID,
    restaurant_id: UUID,
) -> EmployeeInvitation:
    """
    Revokes a pending invitation so it can no longer be accepted.
    """
    inv = session.exec(
        select(EmployeeInvitation)
        .join(Employee, EmployeeInvitation.employee_id == Employee.id)
        .where(
            EmployeeInvitation.id == invitation_id,
            Employee.restaurant_id == restaurant_id,
        )
    ).first()

    if not inv:
        raise ValueError("Invitation not found")

    if inv.accepted_at is not None:
        raise ValueError("Cannot revoke an already accepted invitation")

    now = datetime.now(timezone.utc)
    inv.revoked_at = now
    inv.expires_at = now
    session.add(inv)
    session.commit()
    session.refresh(inv)
    return inv


def validate_invitation_token(session: Session, token: str) -> dict:
    """
    Validates an invitation token without consuming it.
    Returns invitation and restaurant metadata for the acceptance UI.
    """
    hashed = hash_token(token.strip())
    inv_data = session.exec(
        select(EmployeeInvitation, Employee, Restaurant, Role.name)
        .join(Employee, EmployeeInvitation.employee_id == Employee.id)
        .join(Restaurant, Restaurant.id == Employee.restaurant_id)
        .outerjoin(EmployeeRole, EmployeeRole.employee_id == Employee.id)
        .outerjoin(Role, Role.id == EmployeeRole.role_id)
        .where(EmployeeInvitation.token_hash == hashed)
    ).first()

    if not inv_data:
        raise ValueError("Invalid invitation token")

    inv, emp, rest, role_name = inv_data
    now = datetime.now(timezone.utc)

    if inv.revoked_at is not None:
        raise ValueError("This invitation has been revoked")

    if inv.accepted_at is not None:
        raise ValueError("This invitation has already been accepted")

    if inv.expires_at <= now:
        raise ValueError("This invitation has expired")

    return {
        "email": inv.email,
        "first_name": emp.first_name,
        "last_name": emp.last_name,
        "restaurant_name": rest.name,
        "role_name": role_name or "Staff",
        "expires_at": inv.expires_at,
        "is_valid": True,
    }


def accept_invitation(session: Session, token: str, password: str) -> Employee:
    """
    Validates an invitation token, verifies password complexity, and activates the employee account.
    """
    validate_password_strength(password)
    hashed_token = hash_token(token.strip())

    invitation = session.exec(
        select(EmployeeInvitation).where(EmployeeInvitation.token_hash == hashed_token)
    ).first()

    if not invitation:
        raise ValueError("Invalid or expired invitation token")

    if invitation.revoked_at is not None:
        raise ValueError("This invitation has been revoked")

    if invitation.accepted_at is not None:
        raise ValueError("Invitation has already been accepted")

    now = datetime.now(timezone.utc)
    if invitation.expires_at <= now:
        raise ValueError("Invitation has expired")

    employee = session.get(Employee, invitation.employee_id)
    if not employee:
        raise ValueError("Employee not found")

    employee.password_hash = hash_password(password)
    employee.status = EmployeeStatus.ACTIVE
    employee.updated_at = now

    invitation.accepted_at = now
    session.add(employee)
    session.add(invitation)

    session.commit()
    session.refresh(employee)
    return employee
