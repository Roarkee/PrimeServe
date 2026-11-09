import uuid
from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import UniqueConstraint
from sqlmodel import DateTime, Field, SQLModel

AUTH_SCHEMA = "prime_auth"


class RestaurantStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"


class BranchStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class EmployeeStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class DeviceType(str, Enum):
    POS = "pos"
    KDS = "kds"
    CASHIER = "cashier"
    MANAGER = "manager"
    OTHER = "other"


class DeviceStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    REVOKED = "revoked"


class Restaurant(SQLModel, table=True):
    __tablename__ = "restaurants"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(max_length=100, nullable=False)
    code: str = Field(max_length=50, nullable=False, unique=True, index=True)
    business_email: str = Field(max_length=100, nullable=False)
    business_phone: str | None = Field(default=None, max_length=20)
    business_address: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=255)
    status: RestaurantStatus = Field(default=RestaurantStatus.ACTIVE, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )


class Branch(SQLModel, table=True):
    __tablename__ = "branches"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "code", name="uq_prime_auth_branches_restaurant_code"),
        {"schema": AUTH_SCHEMA},
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    restaurant_id: uuid.UUID = Field(
        foreign_key="prime_auth.restaurants.id",
        nullable=False,
        index=True,
    )
    name: str = Field(max_length=100, nullable=False)
    code: str = Field(max_length=50, nullable=False)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    status: BranchStatus = Field(default=BranchStatus.ACTIVE, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )


class Employee(SQLModel, table=True):
    __tablename__ = "employees"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    restaurant_id: uuid.UUID = Field(
        foreign_key="prime_auth.restaurants.id",
        nullable=False,
        index=True,
    )
    first_name: str = Field(max_length=50, nullable=False)
    last_name: str = Field(max_length=50, nullable=False)
    email: str = Field(max_length=100, nullable=False, unique=True, index=True)
    phone: str | None = Field(default=None, max_length=20)
    password_hash: str | None = Field(max_length=255, default=None)
    status: EmployeeStatus = Field(default=EmployeeStatus.ACTIVE, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )


class Role(SQLModel, table=True):
    __tablename__ = "roles"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(max_length=50, nullable=False, unique=True)


class Permission(SQLModel, table=True):
    __tablename__ = "permissions"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    code: str = Field(max_length=50, nullable=False, unique=True)
    description: str | None = Field(default=None)


class EmployeeRole(SQLModel, table=True):
    __tablename__ = "employee_roles"
    __table_args__ = {"schema": AUTH_SCHEMA}

    employee_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.employees.id",
    )
    role_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.roles.id",
    )


class RolePermission(SQLModel, table=True):
    __tablename__ = "role_permissions"
    __table_args__ = {"schema": AUTH_SCHEMA}

    role_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.roles.id",
    )
    permission_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.permissions.id",
    )


class EmployeeBranch(SQLModel, table=True):
    __tablename__ = "employee_branches"
    __table_args__ = {"schema": AUTH_SCHEMA}

    employee_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.employees.id",
    )
    branch_id: uuid.UUID = Field(
        primary_key=True,
        foreign_key="prime_auth.branches.id",
    )


class EmployeeInvitation(SQLModel, table=True):
    __tablename__ = "employee_invitations"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    employee_id: uuid.UUID = Field(
        foreign_key="prime_auth.employees.id",
        nullable=False,
        index=True,
    )
    email: str = Field(max_length=100, nullable=False)
    token_hash: str = Field(max_length=255, nullable=False, unique=True)
    expires_at: datetime = Field(nullable=False, sa_type=DateTime(timezone=True))
    accepted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    created_by: uuid.UUID = Field(
        foreign_key="prime_auth.employees.id",
        nullable=False,
    )


class PasswordReset(SQLModel, table=True):
    __tablename__ = "password_resets"
    __table_args__ = {"schema": AUTH_SCHEMA}

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    employee_id: uuid.UUID = Field(
        foreign_key="prime_auth.employees.id",
        nullable=False,
        index=True,
    )
    token_hash: str = Field(max_length=255, nullable=False, unique=True)
    expires_at: datetime = Field(nullable=False, sa_type=DateTime(timezone=True))
    used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )


class Device(SQLModel, table=True):
    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "device_identifier", name="uq_prime_auth_devices_restaurant_identifier"),
        {"schema": AUTH_SCHEMA},
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    restaurant_id: uuid.UUID = Field(
        foreign_key="prime_auth.restaurants.id",
        nullable=False,
        index=True,
    )
    branch_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="prime_auth.branches.id",
        index=True,
    )
    name: str = Field(max_length=100, nullable=False)
    device_type: DeviceType = Field(nullable=False)
    device_identifier: str = Field(max_length=100, nullable=False, index=True)
    api_key_hash: str = Field(max_length=255, nullable=False)
    status: DeviceStatus = Field(default=DeviceStatus.ACTIVE, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    last_seen_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    registered_by: uuid.UUID = Field(
        foreign_key="prime_auth.employees.id",
        nullable=False,
    )
