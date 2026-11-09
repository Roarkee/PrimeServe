from datetime import datetime, timezone
import re
from uuid import UUID
from sqlmodel import Session, select

from ..models import (
    Branch,
    BranchStatus,
    Employee,
    EmployeeBranch,
    EmployeeRole,
    EmployeeStatus,
    Restaurant,
    RestaurantStatus,
    Role,
)
from ..schemas import RestaurantRegisterRequest, RestaurantUpdateRequest
from ..security.hashing import hash_password, validate_password_strength
from ..security.jwt_utils import create_access_token, create_refresh_token


def normalize_code(code: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", code.strip().upper())
    if not cleaned:
        raise ValueError("Invalid code: must contain alphanumeric characters")
    return cleaned


def register_restaurant(
    session: Session,
    data: RestaurantRegisterRequest,
) -> tuple[Restaurant, Employee, str, str]:
    """
    Atomically registers a new restaurant, creates the initial Owner employee,
    assigns the OWNER role, and creates an initial Main branch.
    All operations execute in a single database transaction with automatic rollback on error.
    """
    validate_password_strength(data.password)

    rest_code = normalize_code(data.code)
    owner_email = data.email.strip().lower()

    # 1. Check restaurant code uniqueness
    existing_rest = session.exec(
        select(Restaurant).where(Restaurant.code == rest_code)
    ).first()
    if existing_rest:
        raise ValueError("A restaurant with this unique code already exists")

    # 2. Check owner email uniqueness
    existing_emp = session.exec(
        select(Employee).where(Employee.email == owner_email)
    ).first()
    if existing_emp:
        raise ValueError("An account with this email address already exists")

    # 3. Create Restaurant
    restaurant = Restaurant(
        name=data.name.strip(),
        code=rest_code,
        business_email=data.business_email.strip().lower(),
        business_phone=data.business_phone.strip() if data.business_phone else None,
        business_address=data.business_address.strip() if data.business_address else None,
        logo_url=data.logo_url.strip() if data.logo_url else None,
        status=RestaurantStatus.ACTIVE,
    )

    try:
        session.add(restaurant)
        session.flush()

        # 4. Create Owner Employee
        owner = Employee(
            restaurant_id=restaurant.id,
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            email=owner_email,
            phone=data.phone.strip() if data.phone else None,
            password_hash=hash_password(data.password),
            status=EmployeeStatus.ACTIVE,
        )
        session.add(owner)
        session.flush()

        # 5. Find or create OWNER role
        owner_role = session.exec(select(Role).where(Role.name == "OWNER")).first()
        if not owner_role:
            # Fallback to ADMIN if OWNER not seeded yet, or create OWNER
            owner_role = Role(name="OWNER")
            session.add(owner_role)
            session.flush()

        session.add(EmployeeRole(employee_id=owner.id, role_id=owner_role.id))

        # 6. Create default Main Branch
        main_branch = Branch(
            restaurant_id=restaurant.id,
            name="Main Branch",
            code="MAIN",
            address=data.business_address.strip() if data.business_address else None,
            phone=data.business_phone.strip() if data.business_phone else None,
            status=BranchStatus.ACTIVE,
        )
        session.add(main_branch)
        session.flush()

        # Assign owner to Main Branch
        session.add(EmployeeBranch(employee_id=owner.id, branch_id=main_branch.id))

        session.commit()
        session.refresh(restaurant)
        session.refresh(owner)

        session.refresh(main_branch)

        access_token = create_access_token(
            session=session,
            employee_id=owner.id,
            restaurant_id=restaurant.id,
            branch_ids=[main_branch.id],
        )
        refresh_token = create_refresh_token(
            employee_id=owner.id,
            restaurant_id=restaurant.id,
        )

        return restaurant, owner, main_branch, access_token, refresh_token

    except Exception:
        session.rollback()
        raise


def get_restaurant(session: Session, restaurant_id: UUID) -> Restaurant | None:
    return session.get(Restaurant, restaurant_id)


def update_restaurant(
    session: Session,
    restaurant_id: UUID,
    data: RestaurantUpdateRequest,
) -> Restaurant:
    restaurant = session.get(Restaurant, restaurant_id)
    if not restaurant:
        raise ValueError("Restaurant not found")

    if data.name is not None:
        restaurant.name = data.name.strip()
    if data.business_phone is not None:
        restaurant.business_phone = data.business_phone.strip() if data.business_phone else None
    if data.business_address is not None:
        restaurant.business_address = data.business_address.strip() if data.business_address else None
    if data.logo_url is not None:
        restaurant.logo_url = data.logo_url.strip() if data.logo_url else None

    restaurant.updated_at = datetime.now(timezone.utc)
    session.add(restaurant)
    session.commit()
    session.refresh(restaurant)
    return restaurant
