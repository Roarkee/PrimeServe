from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import (
    BranchStatus,
    DeviceStatus,
    DeviceType,
    EmployeeStatus,
    RestaurantStatus,
)


# Restaurant Schemas
class RestaurantRegisterRequest(BaseModel):
   
    name: str = Field(..., min_length=2, max_length=100)
    code: str = Field(..., min_length=2, max_length=50)
    business_email: EmailStr
    business_phone: str | None = Field(default=None, max_length=20)
    business_address: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=255)

    # Owner details
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)


class RestaurantUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    business_phone: str | None = Field(default=None, max_length=20)
    business_address: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=255)


class RestaurantResponse(BaseModel):
    id: UUID
    name: str
    code: str
    business_email: EmailStr
    business_phone: str | None = None
    business_address: str | None = None
    logo_url: str | None = None
    status: RestaurantStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)



# Branch Schemas
class BranchCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=50)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=50)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=20)


class BranchStatusUpdate(BaseModel):
    status: BranchStatus

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v


class BranchResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    name: str
    code: str
    address: str | None = None
    phone: str | None = None
    status: BranchStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)




# Employee Schemas
class EmployeeCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    role_id: UUID
    branch_ids: list[UUID] = []


class EmployeeUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    phone: str | None = Field(default=None, max_length=20)
    role_id: UUID | None = None
    branch_ids: list[UUID] | None = None


class EmployeeStatusUpdate(BaseModel):
    status: EmployeeStatus

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v


class EmployeeBranchAssignRequest(BaseModel):
    branch_ids: list[UUID]


class EmployeeResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None = None
    status: EmployeeStatus
    roles: list[str] = []
    branches: list[BranchResponse] = []
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EmployeeProfileResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None = None
    status: EmployeeStatus
    roles: list[str] = []
    permissions: list[str] = []
    branches: list[BranchResponse] = []

    model_config = ConfigDict(from_attributes=True)



# Invitation Schemas
class InvitationCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    role_id: UUID
    branch_ids: list[UUID] = []


class InvitationValidateResponse(BaseModel):
    email: str
    first_name: str
    last_name: str
    restaurant_name: str
    role_name: str
    expires_at: datetime
    is_valid: bool


class InvitationAccept(BaseModel):
    token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=8, max_length=128)


class InvitationResponse(BaseModel):
    id: UUID
    employee_id: UUID
    email: str
    first_name: str | None = None
    last_name: str | None = None
    role_name: str | None = None
    expires_at: datetime
    accepted_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime
    status: str  # pending, accepted, expired, revoked

    model_config = ConfigDict(from_attributes=True)


class EmployeeInvitationResponse(BaseModel):
    employee: EmployeeResponse
    invitation_token: str


# Device Schemas
class DeviceRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    device_type: DeviceType
    device_identifier: str = Field(..., min_length=1, max_length=100)
    branch_id: UUID | None = None

    @field_validator("device_type", mode="before")
    @classmethod
    def normalize_device_type(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v


class DeviceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    branch_id: UUID | None = None


class DeviceStatusUpdate(BaseModel):
    status: DeviceStatus

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v


class DeviceResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    branch_id: UUID | None = None
    name: str
    device_type: DeviceType
    device_identifier: str
    status: DeviceStatus
    created_at: datetime
    last_seen_at: datetime | None = None
    revoked_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DeviceRegisterResponse(BaseModel):
    device: DeviceResponse
    api_key: str  # Plaintext key returned ONCE


class DeviceTokenRequest(BaseModel):
    device_identifier: str | None = None
    device_id: UUID | None = None
    api_key: str = Field(..., min_length=1)


class DeviceTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    device_id: UUID | None = None
    device: DeviceResponse | None = None


# Auth & Token Schemas
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)
    device_id: UUID | None = None
    device_identifier: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RestaurantRegisterResponse(BaseModel):
    restaurant: RestaurantResponse
    owner: EmployeeResponse
    main_branch: BranchResponse
    tokens: TokenResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class MessageResponse(BaseModel):
    message: str


class RoleResponse(BaseModel):
    id: UUID
    name: str
    permissions: list[str] = []

    model_config = ConfigDict(from_attributes=True)


class PermissionResponse(BaseModel):
    id: UUID
    code: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)
