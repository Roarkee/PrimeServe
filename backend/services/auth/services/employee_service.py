from datetime import datetime, timezone
from uuid import UUID
from sqlmodel import Session, select

from ..models import (
    Branch,
    Employee,
    EmployeeBranch,
    EmployeeRole,
    EmployeeStatus,
    Role,
)
from ..schemas import EmployeeCreate, EmployeeUpdate
from ..security.hashing import hash_password, validate_password_strength, verify_password
from ..utils import get_user_roles
from .invitation_service import create_employee_invitation


def check_role_assignment_privilege(
    session: Session,
    target_role_name: str,
    current_employee: Employee,
) -> None:
    """
    Prevents privilege escalation:
    - Only OWNER can assign OWNER.
    - Only OWNER or MANAGER can assign MANAGER.
    """
    creator_roles = [r.upper() for r in get_user_roles(session, current_employee.id)]
    target = target_role_name.upper()

    if target == "OWNER" and "OWNER" not in creator_roles:
        raise ValueError("Unauthorized: only a Restaurant Owner can assign the Owner role")

    if target == "MANAGER" and ("OWNER" not in creator_roles and "MANAGER" not in creator_roles):
        raise ValueError("Unauthorized: only an Owner or Manager can assign the Manager role")


def count_active_owners(session: Session, restaurant_id: UUID) -> int:
    """
    Counts active employees with the OWNER role in the given restaurant.
    """
    active_owners = session.exec(
        select(Employee.id)
        .join(EmployeeRole, EmployeeRole.employee_id == Employee.id)
        .join(Role, Role.id == EmployeeRole.role_id)
        .where(
            Employee.restaurant_id == restaurant_id,
            Employee.status == EmployeeStatus.ACTIVE,
            Role.name == "OWNER",
        )
    ).all()
    return len(active_owners)


def create_employee_with_invitation(
    session: Session,
    employee_data: EmployeeCreate,
    current_employee: Employee,
) -> tuple[Employee, str]:
    """
    Creates a new inactive employee record scoped to current_employee's restaurant,
    assigns the requested role and branches, and generates an invitation token.
    Enforces privilege escalation protections.
    """
    norm_email = employee_data.email.strip().lower()
    existing_employee = session.exec(
        select(Employee).where(Employee.email == norm_email)
    ).first()

    if existing_employee:
        raise ValueError("An employee with this email already exists")

    role = session.exec(
        select(Role).where(Role.id == employee_data.role_id)
    ).first()

    if not role:
        raise ValueError("Invalid role assignment: role does not exist")

    # Privilege escalation protection
    check_role_assignment_privilege(session, role.name, current_employee)

    # Verify branch IDs belong to current_employee's restaurant
    branches = []
    if employee_data.branch_ids:
        for b_id in employee_data.branch_ids:
            branch = session.exec(
                select(Branch).where(
                    Branch.id == b_id,
                    Branch.restaurant_id == current_employee.restaurant_id,
                )
            ).first()
            if not branch:
                raise ValueError(f"Branch {b_id} does not belong to your restaurant")
            branches.append(branch)

    employee = Employee(
        restaurant_id=current_employee.restaurant_id,
        first_name=employee_data.first_name.strip(),
        last_name=employee_data.last_name.strip(),
        email=norm_email,
        phone=employee_data.phone.strip() if employee_data.phone else None,
        password_hash=None,
        status=EmployeeStatus.INACTIVE,
    )
    try:
        session.add(employee)
        session.flush()

        employee_role = EmployeeRole(
            employee_id=employee.id,
            role_id=role.id,
        )
        session.add(employee_role)

        for branch in branches:
            session.add(EmployeeBranch(employee_id=employee.id, branch_id=branch.id))

        token = create_employee_invitation(
            session=session,
            employee=employee,
            current_employee=current_employee,
        )

        session.commit()
        session.refresh(employee)

        return employee, token

    except Exception:
        session.rollback()
        raise


def list_restaurant_employees(session: Session, restaurant_id: UUID) -> list[Employee]:
    """
    Returns all employees strictly scoped to the specified restaurant.
    """
    return list(
        session.exec(
            select(Employee)
            .where(Employee.restaurant_id == restaurant_id)
            .order_by(Employee.created_at.desc())
        ).all()
    )


def get_restaurant_employee(
    session: Session,
    employee_id: UUID,
    restaurant_id: UUID,
) -> Employee | None:
    """
    Retrieves an employee strictly verifying ownership by the specified restaurant.
    """
    return session.exec(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.restaurant_id == restaurant_id,
        )
    ).first()


def update_restaurant_employee(
    session: Session,
    employee_id: UUID,
    restaurant_id: UUID,
    update_data: EmployeeUpdate,
    current_employee: Employee,
) -> Employee:
    """
    Updates an employee's details, role, or branch assignments within the caller's restaurant.
    Protects the last active owner from being demoted.
    """
    employee = get_restaurant_employee(session, employee_id, restaurant_id)
    if not employee:
        raise ValueError("Employee not found")

    if update_data.first_name is not None:
        employee.first_name = update_data.first_name.strip()
    if update_data.last_name is not None:
        employee.last_name = update_data.last_name.strip()
    if update_data.phone is not None:
        employee.phone = update_data.phone.strip() if update_data.phone else None

    # Handle Role Update
    if update_data.role_id is not None:
        role = session.exec(select(Role).where(Role.id == update_data.role_id)).first()
        if not role:
            raise ValueError("Invalid role assignment: role does not exist")

        check_role_assignment_privilege(session, role.name, current_employee)

        current_roles = get_user_roles(session, employee.id)
        if "OWNER" in current_roles and role.name != "OWNER":
            if count_active_owners(session, restaurant_id) <= 1:
                raise ValueError("Cannot demote the last active owner of the restaurant")

        # Update role assignment
        existing_roles = session.exec(
            select(EmployeeRole).where(EmployeeRole.employee_id == employee.id)
        ).all()
        for er in existing_roles:
            session.delete(er)

        session.add(EmployeeRole(employee_id=employee.id, role_id=role.id))

    # Handle Branch Assignment Updates
    if update_data.branch_ids is not None:
        # Verify branches
        for b_id in update_data.branch_ids:
            branch = session.exec(
                select(Branch).where(
                    Branch.id == b_id,
                    Branch.restaurant_id == restaurant_id,
                )
            ).first()
            if not branch:
                raise ValueError(f"Branch {b_id} does not belong to your restaurant")

        # Clear existing branch links
        existing_branches = session.exec(
            select(EmployeeBranch).where(EmployeeBranch.employee_id == employee.id)
        ).all()
        for eb in existing_branches:
            session.delete(eb)

        for b_id in update_data.branch_ids:
            session.add(EmployeeBranch(employee_id=employee.id, branch_id=b_id))

    employee.updated_at = datetime.now(timezone.utc)
    session.add(employee)
    session.commit()
    session.refresh(employee)
    return employee


def assign_employee_branches(
    session: Session,
    employee_id: UUID,
    restaurant_id: UUID,
    branch_ids: list[UUID],
) -> list[Branch]:
    """
    Assigns an employee to a set of branches belonging to the restaurant.
    """
    employee = get_restaurant_employee(session, employee_id, restaurant_id)
    if not employee:
        raise ValueError("Employee not found")

    assigned_branches = []
    for b_id in branch_ids:
        branch = session.exec(
            select(Branch).where(
                Branch.id == b_id,
                Branch.restaurant_id == restaurant_id,
            )
        ).first()
        if not branch:
            raise ValueError(f"Branch {b_id} does not belong to your restaurant")
        assigned_branches.append(branch)

    # Clear and re-add
    existing = session.exec(
        select(EmployeeBranch).where(EmployeeBranch.employee_id == employee.id)
    ).all()
    for eb in existing:
        session.delete(eb)

    for branch in assigned_branches:
        session.add(EmployeeBranch(employee_id=employee.id, branch_id=branch.id))

    session.commit()
    return assigned_branches


def remove_employee_branch(
    session: Session,
    employee_id: UUID,
    restaurant_id: UUID,
    branch_id: UUID,
) -> None:
    """
    Removes branch access from an employee.
    """
    employee = get_restaurant_employee(session, employee_id, restaurant_id)
    if not employee:
        raise ValueError("Employee not found")

    link = session.exec(
        select(EmployeeBranch).where(
            EmployeeBranch.employee_id == employee_id,
            EmployeeBranch.branch_id == branch_id,
        )
    ).first()

    if link:
        session.delete(link)
        session.commit()


def update_employee_status(
    session: Session,
    employee_id: UUID,
    restaurant_id: UUID,
    new_status: EmployeeStatus,
    current_employee: Employee,
) -> Employee:
    """
    Suspends or reactivates an employee within the caller's restaurant.
    Prevents self-suspension/deactivation and protects the last active owner.
    """
    if employee_id == current_employee.id:
        raise ValueError("Employees cannot change their own account status")

    employee = get_restaurant_employee(session, employee_id, restaurant_id)
    if not employee:
        raise ValueError("Employee not found")

    # Last active owner protection
    if new_status in (EmployeeStatus.INACTIVE, EmployeeStatus.SUSPENDED):
        roles = get_user_roles(session, employee.id)
        if "OWNER" in roles:
            if count_active_owners(session, restaurant_id) <= 1:
                raise ValueError("Cannot deactivate or suspend the last active owner of the restaurant")

    employee.status = new_status
    employee.updated_at = datetime.now(timezone.utc)
    session.add(employee)
    session.commit()
    session.refresh(employee)
    return employee


def change_employee_password(
    session: Session,
    employee: Employee,
    current_password: str,
    new_password: str,
) -> None:
    """
    Changes password for an authenticated employee after verifying their current password.
    """
    validate_password_strength(new_password)

    if not employee.password_hash or not verify_password(current_password, employee.password_hash):
        raise ValueError("Incorrect current password")

    employee.password_hash = hash_password(new_password)
    employee.updated_at = datetime.now(timezone.utc)
    session.add(employee)
    session.commit()
