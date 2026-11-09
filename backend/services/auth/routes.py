from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from .authentication import login_employee
from .database import get_session
from .dependencies import get_current_employee, require_permission
from .models import (
    Branch,
    BranchStatus,
    Device,
    DeviceStatus,
    Employee,
    EmployeeStatus,
    Permission,
    Restaurant,
    Role,
    RolePermission,
)
from .schemas import (
    BranchCreate,
    BranchResponse,
    BranchStatusUpdate,
    BranchUpdate,
    DeviceRegisterRequest,
    DeviceRegisterResponse,
    DeviceResponse,
    DeviceStatusUpdate,
    DeviceTokenRequest,
    DeviceTokenResponse,
    DeviceUpdateRequest,
    EmployeeBranchAssignRequest,
    EmployeeCreate,
    EmployeeInvitationResponse,
    EmployeeProfileResponse,
    EmployeeResponse,
    EmployeeStatusUpdate,
    EmployeeUpdate,
    InvitationAccept,
    InvitationCreate,
    InvitationResponse,
    InvitationValidateResponse,
    LoginRequest,
    MessageResponse,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PermissionResponse,
    RefreshTokenRequest,
    RestaurantRegisterRequest,
    RestaurantRegisterResponse,
    RestaurantResponse,
    RestaurantUpdateRequest,
    RoleResponse,
    TokenResponse,
)
from .security.jwt_utils import (
    create_access_token,
    create_refresh_token,
    verify_refresh_token,
)
from .services.branch_service import (
    create_branch,
    get_branch,
    list_branches,
    update_branch,
    update_branch_status,
)
from .services.device_service import (
    authenticate_device,
    get_device,
    list_devices,
    register_device,
    revoke_device,
    update_device,
    update_device_status,
)
from .services.employee_service import (
    assign_employee_branches,
    change_employee_password,
    create_employee_with_invitation,
    get_restaurant_employee,
    list_restaurant_employees,
    remove_employee_branch,
    update_employee_status,
    update_restaurant_employee,
)
from .services.invitation_service import (
    accept_invitation,
    list_restaurant_invitations,
    resend_invitation,
    revoke_invitation,
    validate_invitation_token,
)
from .services.password_reset_service import (
    confirm_password_reset,
    create_password_reset_token,
)
from .services.restaurant_service import (
    get_restaurant,
    register_restaurant,
    update_restaurant,
)
from .utils import (
    get_employee_branches,
    get_user_permissions,
    get_user_roles,
)

# ========================================================
# Helper Functions
# ========================================================

def build_employee_response(session: Session, emp: Employee) -> EmployeeResponse:
    roles = get_user_roles(session, emp.id)
    branches = [
        BranchResponse.model_validate(b)
        for b in get_employee_branches(session, emp.id)
    ]
    return EmployeeResponse(
        id=emp.id,
        restaurant_id=emp.restaurant_id,
        first_name=emp.first_name,
        last_name=emp.last_name,
        email=emp.email,
        phone=emp.phone,
        status=emp.status,
        roles=roles,
        branches=branches,
        created_at=emp.created_at,
    )


# ========================================================
# 1. /auth Router
# ========================================================
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post("/login", response_model=TokenResponse)
def login(login_data: LoginRequest, session: Session = Depends(get_session)):
    try:
        return login_employee(session, login_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


@auth_router.post("/refresh", response_model=TokenResponse)
def refresh(refresh_data: RefreshTokenRequest, session: Session = Depends(get_session)):
    try:
        payload = verify_refresh_token(refresh_data.refresh_token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        employee_id = UUID(str(payload["sub"]))
        restaurant_id = UUID(str(payload["restaurant_id"]))
    except (ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token claims",
            headers={"WWW-Authenticate": "Bearer"},
        )

    employee = session.get(Employee, employee_id)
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

    if employee.restaurant_id != restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Restaurant identifier mismatch",
            headers={"WWW-Authenticate": "Bearer"},
        )

    new_access_token = create_access_token(
        session=session,
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
    )
    new_refresh_token = create_refresh_token(
        employee_id=employee.id,
        restaurant_id=employee.restaurant_id,
    )

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
    )


@auth_router.get("/me", response_model=EmployeeProfileResponse)
def get_current_user_profile(
    current_employee: Employee = Depends(get_current_employee),
    session: Session = Depends(get_session),
):
    roles = get_user_roles(session, current_employee.id)
    permissions = get_user_permissions(session, current_employee.id)
    branches = [
        BranchResponse.model_validate(b)
        for b in get_employee_branches(session, current_employee.id)
    ]

    return EmployeeProfileResponse(
        id=current_employee.id,
        restaurant_id=current_employee.restaurant_id,
        first_name=current_employee.first_name,
        last_name=current_employee.last_name,
        email=current_employee.email,
        phone=current_employee.phone,
        status=current_employee.status,
        roles=roles,
        permissions=permissions,
        branches=branches,
    )


@auth_router.post("/change-password", response_model=MessageResponse)
def change_password(
    password_data: PasswordChangeRequest,
    current_employee: Employee = Depends(get_current_employee),
    session: Session = Depends(get_session),
):
    try:
        change_employee_password(
            session=session,
            employee=current_employee,
            current_password=password_data.current_password,
            new_password=password_data.new_password,
        )
        return MessageResponse(message="Password changed successfully")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.post("/password-reset/request", response_model=MessageResponse)
def request_password_reset(
    reset_data: PasswordResetRequest,
    session: Session = Depends(get_session),
):
    create_password_reset_token(session, reset_data.email)
    return MessageResponse(
        message="If an active account exists with this email, a password reset link has been generated."
    )


@auth_router.post("/password-reset/confirm", response_model=EmployeeResponse)
def confirm_password_reset_route(
    reset_confirm: PasswordResetConfirm,
    session: Session = Depends(get_session),
):
    try:
        employee = confirm_password_reset(
            session=session,
            token=reset_confirm.token,
            new_password=reset_confirm.new_password,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# Backward compatibility endpoints under /auth
@auth_router.post("/invitation/accept", response_model=EmployeeResponse)
def accept_invitation_compat(
    invitation_data: InvitationAccept,
    session: Session = Depends(get_session),
):
    try:
        employee = accept_invitation(
            session=session,
            token=invitation_data.token,
            password=invitation_data.password,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.post("/employees", response_model=EmployeeInvitationResponse)
def register_employees_compat(
    employee_data: EmployeeCreate,
    current_employee: Employee = Depends(require_permission("employee:create")),
    session: Session = Depends(get_session),
):
    try:
        employee, token = create_employee_with_invitation(
            session=session,
            employee_data=employee_data,
            current_employee=current_employee,
        )
        return EmployeeInvitationResponse(
            employee=build_employee_response(session, employee),
            invitation_token=token,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.get("/employees", response_model=list[EmployeeResponse])
def list_employees_compat(
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    employees = list_restaurant_employees(session, current_employee.restaurant_id)
    return [build_employee_response(session, emp) for emp in employees]


@auth_router.get("/employees/{employee_id}", response_model=EmployeeResponse)
def get_employee_compat(
    employee_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    employee = get_restaurant_employee(session, employee_id, current_employee.restaurant_id)
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return build_employee_response(session, employee)


@auth_router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
def update_employee_compat(
    employee_id: UUID,
    update_data: EmployeeUpdate,
    current_employee: Employee = Depends(require_permission("employee:update")),
    session: Session = Depends(get_session),
):
    try:
        employee = update_restaurant_employee(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            update_data=update_data,
            current_employee=current_employee,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.patch("/employees/{employee_id}/status", response_model=EmployeeResponse)
def update_status_compat(
    employee_id: UUID,
    status_data: EmployeeStatusUpdate,
    current_employee: Employee = Depends(require_permission("employee:suspend")),
    session: Session = Depends(get_session),
):
    try:
        employee = update_employee_status(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            new_status=status_data.status,
            current_employee=current_employee,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.get("/roles", response_model=list[Role])
def roles_compat(
    session: Session = Depends(get_session),
    current_user: Employee = Depends(require_permission("employee:view")),
):
    return session.exec(select(Role).order_by(Role.name)).all()


# 2. /restaurants Router

restaurant_router = APIRouter(prefix="/restaurants", tags=["Restaurants"])


@restaurant_router.post(
    "/register",
    response_model=RestaurantRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_restaurant_route(
    data: RestaurantRegisterRequest,
    session: Session = Depends(get_session),
):
    """
    Public restaurant registration: creates restaurant, initial owner employee,
    assigns the OWNER role, and creates the default Main branch in one atomic transaction.
    """
    try:
        restaurant, owner, main_branch, access_token, refresh_token = register_restaurant(session, data)
        return RestaurantRegisterResponse(
            restaurant=RestaurantResponse.model_validate(restaurant),
            owner=build_employee_response(session, owner),
            main_branch=BranchResponse.model_validate(main_branch),
            tokens=TokenResponse(access_token=access_token, refresh_token=refresh_token),
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
        )
    except ValueError as e:
        if "already exists" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@restaurant_router.get("/me", response_model=RestaurantResponse)
def get_current_restaurant(
    current_employee: Employee = Depends(require_permission("restaurant:view")),
    session: Session = Depends(get_session),
):
    """
    Returns the authenticated employee's restaurant profile.
    """
    restaurant = get_restaurant(session, current_employee.restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return RestaurantResponse.model_validate(restaurant)


@restaurant_router.patch("/me", response_model=RestaurantResponse)
def update_current_restaurant(
    data: RestaurantUpdateRequest,
    current_employee: Employee = Depends(require_permission("restaurant:update")),
    session: Session = Depends(get_session),
):
    """
    Updates the authenticated employee's restaurant profile.
    """
    try:
        restaurant = update_restaurant(session, current_employee.restaurant_id, data)
        return RestaurantResponse.model_validate(restaurant)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ========================================================
# 3. /branches Router
# ========================================================
branch_router = APIRouter(prefix="/branches", tags=["Branches"])


@branch_router.post("", response_model=BranchResponse, status_code=status.HTTP_201_CREATED)
def create_branch_route(
    data: BranchCreate,
    current_employee: Employee = Depends(require_permission("branch:create")),
    session: Session = Depends(get_session),
):
    """
    Creates a new branch scoped to the authenticated manager's restaurant.
    """
    try:
        branch = create_branch(session, current_employee.restaurant_id, data)
        return BranchResponse.model_validate(branch)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@branch_router.get("", response_model=list[BranchResponse])
def list_branches_route(
    current_employee: Employee = Depends(require_permission("branch:view")),
    session: Session = Depends(get_session),
):
    """
    Lists all branches belonging strictly to the caller's restaurant.
    """
    branches = list_branches(session, current_employee.restaurant_id)
    return [BranchResponse.model_validate(b) for b in branches]


@branch_router.get("/{branch_id}", response_model=BranchResponse)
def get_branch_route(
    branch_id: UUID,
    current_employee: Employee = Depends(require_permission("branch:view")),
    session: Session = Depends(get_session),
):
    """
    Retrieves details of a branch belonging to the caller's restaurant.
    """
    branch = get_branch(session, branch_id, current_employee.restaurant_id)
    if not branch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")
    return BranchResponse.model_validate(branch)


@branch_router.patch("/{branch_id}", response_model=BranchResponse)
def update_branch_route(
    branch_id: UUID,
    data: BranchUpdate,
    current_employee: Employee = Depends(require_permission("branch:update")),
    session: Session = Depends(get_session),
):
    """
    Updates branch details within the caller's restaurant.
    """
    try:
        branch = update_branch(session, branch_id, current_employee.restaurant_id, data)
        return BranchResponse.model_validate(branch)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@branch_router.patch("/{branch_id}/status", response_model=BranchResponse)
def update_branch_status_route(
    branch_id: UUID,
    status_data: BranchStatusUpdate,
    current_employee: Employee = Depends(require_permission("branch:update")),
    session: Session = Depends(get_session),
):
    """
    Activates or deactivates a branch within the caller's restaurant.
    """
    try:
        branch = update_branch_status(session, branch_id, current_employee.restaurant_id, status_data.status)
        return BranchResponse.model_validate(branch)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# 4. /employees Router
employee_router = APIRouter(prefix="/employees", tags=["Employees"])


@employee_router.get("", response_model=list[EmployeeResponse])
def list_employees_route(
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    employees = list_restaurant_employees(session, current_employee.restaurant_id)
    return [build_employee_response(session, emp) for emp in employees]


@employee_router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee_route(
    employee_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    employee = get_restaurant_employee(session, employee_id, current_employee.restaurant_id)
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return build_employee_response(session, employee)


@employee_router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee_route(
    employee_id: UUID,
    update_data: EmployeeUpdate,
    current_employee: Employee = Depends(require_permission("employee:update")),
    session: Session = Depends(get_session),
):
    try:
        employee = update_restaurant_employee(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            update_data=update_data,
            current_employee=current_employee,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@employee_router.patch("/{employee_id}/status", response_model=EmployeeResponse)
def update_status_route(
    employee_id: UUID,
    status_data: EmployeeStatusUpdate,
    current_employee: Employee = Depends(require_permission("employee:suspend")),
    session: Session = Depends(get_session),
):
    try:
        employee = update_employee_status(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            new_status=status_data.status,
            current_employee=current_employee,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@employee_router.post("/{employee_id}/branches", response_model=list[BranchResponse])
def assign_branches_route(
    employee_id: UUID,
    data: EmployeeBranchAssignRequest,
    current_employee: Employee = Depends(require_permission("employee:update")),
    session: Session = Depends(get_session),
):
    """
    Assigns an employee to branches belonging to the restaurant.
    """
    try:
        branches = assign_employee_branches(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            branch_ids=data.branch_ids,
        )
        return [BranchResponse.model_validate(b) for b in branches]
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@employee_router.delete("/{employee_id}/branches/{branch_id}", response_model=MessageResponse)
def remove_branch_route(
    employee_id: UUID,
    branch_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:update")),
    session: Session = Depends(get_session),
):
    """
    Removes an employee's access to a branch.
    """
    try:
        remove_employee_branch(
            session=session,
            employee_id=employee_id,
            restaurant_id=current_employee.restaurant_id,
            branch_id=branch_id,
        )
        return MessageResponse(message="Branch assignment removed")
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ========================================================
# 5. /invitations Router
# ========================================================
invitation_router = APIRouter(prefix="/invitations", tags=["Invitations"])


@invitation_router.post("", response_model=EmployeeInvitationResponse, status_code=status.HTTP_201_CREATED)
def create_invitation_route(
    data: InvitationCreate,
    current_employee: Employee = Depends(require_permission("employee:invite")),
    session: Session = Depends(get_session),
):
    """
    Invites a new employee: creates inactive Employee record, assigns role and optional branches,
    generates secure invitation token.
    """
    try:
        emp_create = EmployeeCreate(
            first_name=data.first_name,
            last_name=data.last_name,
            email=data.email,
            phone=data.phone,
            role_id=data.role_id,
            branch_ids=data.branch_ids,
        )
        employee, token = create_employee_with_invitation(
            session=session,
            employee_data=emp_create,
            current_employee=current_employee,
        )
        return EmployeeInvitationResponse(
            employee=build_employee_response(session, employee),
            invitation_token=token,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@invitation_router.get("", response_model=list[InvitationResponse])
def list_invitations_route(
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    """
    Lists all invitations for the caller's restaurant.
    """
    invitations = list_restaurant_invitations(session, current_employee.restaurant_id)
    return [InvitationResponse(**inv) for inv in invitations]


@invitation_router.post("/{invitation_id}/resend", response_model=EmployeeInvitationResponse)
def resend_invitation_route(
    invitation_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:invite")),
    session: Session = Depends(get_session),
):
    """
    Resends an invitation with a fresh 48-hour expiration.
    """
    try:
        new_inv, token = resend_invitation(
            session=session,
            invitation_id=invitation_id,
            restaurant_id=current_employee.restaurant_id,
            current_employee=current_employee,
        )
        employee = session.get(Employee, new_inv.employee_id)
        return EmployeeInvitationResponse(
            employee=build_employee_response(session, employee),
            invitation_token=token,
        )
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@invitation_router.post("/{invitation_id}/revoke", response_model=MessageResponse)
def revoke_invitation_route(
    invitation_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:invite")),
    session: Session = Depends(get_session),
):
    """
    Revokes a pending invitation so it can no longer be used.
    """
    try:
        revoke_invitation(session, invitation_id, current_employee.restaurant_id)
        return MessageResponse(message="Invitation revoked successfully")
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@invitation_router.get("/validate", response_model=InvitationValidateResponse)
def validate_invitation_route(
    token: str = Query(..., min_length=1),
    session: Session = Depends(get_session),
):
    """
    Public validation endpoint to preview invitation status before setting password.
    """
    try:
        data = validate_invitation_token(session, token)
        return InvitationValidateResponse(**data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@invitation_router.post("/accept", response_model=EmployeeResponse)
def accept_invitation_route(
    invitation_data: InvitationAccept,
    session: Session = Depends(get_session),
):
    """
    Public endpoint to accept an invitation, set initial password, and activate employee.
    """
    try:
        employee = accept_invitation(
            session=session,
            token=invitation_data.token,
            password=invitation_data.password,
        )
        return build_employee_response(session, employee)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ========================================================
# 6. /devices Router
# ========================================================
device_router = APIRouter(prefix="/devices", tags=["Devices"])


@device_router.post("", response_model=DeviceRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_device_route(
    data: DeviceRegisterRequest,
    current_employee: Employee = Depends(require_permission("device:register")),
    session: Session = Depends(get_session),
):
    """
    Registers a new restaurant device (POS terminal, KDS, Cashier).
    Returns the device record and its unique secret API key (returned only once).
    """
    try:
        device, raw_key = register_device(
            session=session,
            restaurant_id=current_employee.restaurant_id,
            data=data,
            registered_by=current_employee.id,
        )
        return DeviceRegisterResponse(
            device=DeviceResponse.model_validate(device),
            api_key=raw_key,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@device_router.get("", response_model=list[DeviceResponse])
def list_devices_route(
    branch_id: UUID | None = None,
    current_employee: Employee = Depends(require_permission("device:view")),
    session: Session = Depends(get_session),
):
    """
    Lists devices belonging to the caller's restaurant.
    """
    devices = list_devices(session, current_employee.restaurant_id, branch_id=branch_id)
    return [DeviceResponse.model_validate(d) for d in devices]


@device_router.get("/{device_id}", response_model=DeviceResponse)
def get_device_route(
    device_id: UUID,
    current_employee: Employee = Depends(require_permission("device:view")),
    session: Session = Depends(get_session),
):
    """
    Retrieves device details scoped to the caller's restaurant.
    """
    device = get_device(session, device_id, current_employee.restaurant_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return DeviceResponse.model_validate(device)


@device_router.patch("/{device_id}", response_model=DeviceResponse)
def update_device_route(
    device_id: UUID,
    data: DeviceUpdateRequest,
    current_employee: Employee = Depends(require_permission("device:update")),
    session: Session = Depends(get_session),
):
    """
    Updates device name or branch assignment.
    """
    try:
        device = update_device(session, device_id, current_employee.restaurant_id, data)
        return DeviceResponse.model_validate(device)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@device_router.patch("/{device_id}/status", response_model=DeviceResponse)
def update_device_status_route(
    device_id: UUID,
    status_data: DeviceStatusUpdate,
    current_employee: Employee = Depends(require_permission("device:update")),
    session: Session = Depends(get_session),
):
    """
    Activates or deactivates a device.
    """
    try:
        device = update_device_status(session, device_id, current_employee.restaurant_id, status_data.status)
        return DeviceResponse.model_validate(device)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@device_router.post("/{device_id}/revoke", response_model=DeviceResponse)
def revoke_device_route(
    device_id: UUID,
    current_employee: Employee = Depends(require_permission("device:revoke")),
    session: Session = Depends(get_session),
):
    """
    Permanently revokes a device.
    """
    try:
        device = revoke_device(session, device_id, current_employee.restaurant_id)
        return DeviceResponse.model_validate(device)
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@device_router.post("/token", response_model=DeviceTokenResponse)
def device_token_route(
    token_req: DeviceTokenRequest,
    session: Session = Depends(get_session),
):
    """
    Public device authentication: exchanges device identifier and API key
    for a device-scoped access token compatible with Kitchen and Orders services.
    """
    try:
        device, access_token = authenticate_device(
            session=session,
            api_key=token_req.api_key,
            device_identifier=token_req.device_identifier,
            device_id=token_req.device_id,
        )
        return DeviceTokenResponse(
            access_token=access_token,
            token_type="bearer",
            device_id=device.id,
            device=DeviceResponse.model_validate(device),
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


# 7. /roles Router
role_router = APIRouter(prefix="/roles", tags=["Roles"])


@role_router.get("", response_model=list[RoleResponse])
def list_roles_route(
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    """
    Lists all available system roles with their attached permission codes.
    """
    roles = session.exec(select(Role).order_by(Role.name)).all()
    results = []
    for r in roles:
        perms = session.exec(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == r.id)
            .order_by(Permission.code)
        ).all()
        results.append(RoleResponse(id=r.id, name=r.name, permissions=list(perms)))
    return results


@role_router.get("/{role_id}", response_model=RoleResponse)
def get_role_route(
    role_id: UUID,
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    role = session.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    perms = session.exec(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role.id)
        .order_by(Permission.code)
    ).all()
    return RoleResponse(id=role.id, name=role.name, permissions=list(perms))



# 8. /permissions Router

permission_router = APIRouter(prefix="/permissions", tags=["Permissions"])


@permission_router.get("", response_model=list[PermissionResponse])
def list_permissions_route(
    current_employee: Employee = Depends(require_permission("employee:view")),
    session: Session = Depends(get_session),
):
    """
    Lists all system permissions.
    """
    permissions = session.exec(select(Permission).order_by(Permission.code)).all()
    return [PermissionResponse.model_validate(p) for p in permissions]


# Root router combining all routes
router = APIRouter()
router.include_router(auth_router)
router.include_router(restaurant_router)
router.include_router(branch_router)
router.include_router(employee_router)
router.include_router(invitation_router)
router.include_router(device_router)
router.include_router(role_router)
router.include_router(permission_router)
