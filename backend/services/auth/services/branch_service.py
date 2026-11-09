from datetime import datetime, timezone
import re
from uuid import UUID
from sqlmodel import Session, select
from ..models import Branch, BranchStatus
from ..schemas import BranchCreate, BranchUpdate


def normalize_branch_code(code: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", code.strip().upper())
    if not cleaned:
        raise ValueError("Invalid branch code: must contain alphanumeric characters")
    return cleaned


def create_branch(session: Session, restaurant_id: UUID, data: BranchCreate) -> Branch:
    """
    Creates a new branch associated with the authenticated manager's restaurant.
    Enforces branch code uniqueness within the restaurant.
    """
    code = normalize_branch_code(data.code)

    existing = session.exec(
        select(Branch).where(
            Branch.restaurant_id == restaurant_id,
            Branch.code == code,
        )
    ).first()

    if existing:
        raise ValueError("A branch with this code already exists for your restaurant")

    branch = Branch(
        restaurant_id=restaurant_id,
        name=data.name.strip(),
        code=code,
        address=data.address.strip() if data.address else None,
        phone=data.phone.strip() if data.phone else None,
        status=BranchStatus.ACTIVE,
    )
    session.add(branch)
    session.commit()
    session.refresh(branch)
    return branch


def list_branches(session: Session, restaurant_id: UUID) -> list[Branch]:
    """
    Returns all branches belonging to the restaurant.
    """
    return list(
        session.exec(
            select(Branch)
            .where(Branch.restaurant_id == restaurant_id)
            .order_by(Branch.name)
        ).all()
    )


def get_branch(session: Session, branch_id: UUID, restaurant_id: UUID) -> Branch | None:
    """
    Retrieves a branch verifying it belongs to the caller's restaurant.
    """
    return session.exec(
        select(Branch).where(
            Branch.id == branch_id,
            Branch.restaurant_id == restaurant_id,
        )
    ).first()


def update_branch(
    session: Session,
    branch_id: UUID,
    restaurant_id: UUID,
    data: BranchUpdate,
) -> Branch:
    """
    Updates branch details within the caller's restaurant.
    """
    branch = get_branch(session, branch_id, restaurant_id)
    if not branch:
        raise ValueError("Branch not found")

    if data.name is not None:
        branch.name = data.name.strip()

    if data.code is not None:
        new_code = normalize_branch_code(data.code)
        if new_code != branch.code:
            existing = session.exec(
                select(Branch).where(
                    Branch.restaurant_id == restaurant_id,
                    Branch.code == new_code,
                    Branch.id != branch_id,
                )
            ).first()
            if existing:
                raise ValueError("A branch with this code already exists for your restaurant")
            branch.code = new_code

    if data.address is not None:
        branch.address = data.address.strip() if data.address else None
    if data.phone is not None:
        branch.phone = data.phone.strip() if data.phone else None

    branch.updated_at = datetime.now(timezone.utc)
    session.add(branch)
    session.commit()
    session.refresh(branch)
    return branch


def update_branch_status(
    session: Session,
    branch_id: UUID,
    restaurant_id: UUID,
    status: BranchStatus,
) -> Branch:
    """
    Activates or deactivates a branch within the caller's restaurant.
    """
    branch = get_branch(session, branch_id, restaurant_id)
    if not branch:
        raise ValueError("Branch not found")

    branch.status = status
    branch.updated_at = datetime.now(timezone.utc)
    session.add(branch)
    session.commit()
    session.refresh(branch)
    return branch
