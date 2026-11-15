from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from uuid import UUID
from dotenv import load_dotenv
import jwt
from sqlmodel import Session

from ..models import DeviceType
from ..utils import get_device_permissions, get_employee_branches, get_user_permissions

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()

JWT_SECRET_KEY = os.getenv("SECRET_KEY")
if not JWT_SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not configured in the environment")

JWT_ALGO = os.getenv("JWT_ALGO", "HS256")
ACCESS_TOKEN_EXPIRES_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRES_MINUTES", "120"))
REFRESH_TOKEN_EXPIRES_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRES_DAYS", "7"))
DEVICE_TOKEN_EXPIRES_DAYS = int(os.getenv("DEVICE_TOKEN_EXPIRES_DAYS", "30"))


def create_access_token(
    session: Session,
    employee_id: UUID | str,
    restaurant_id: UUID | str,
    permissions: list[str] | None = None,
    branch_ids: list[UUID | str] | None = None,
    target_branch_id: UUID | str | None = None,
    device_id: UUID | str | None = None,
    device_type: str | None = None,
    expires_minutes: int | None = None,
) -> str:
    """
    Creates a signed JWT access token containing subject, restaurant, type, timestamps, and permissions.
    When target_branch_id is specified (e.g. from fixed terminal binding), the token is strictly locked
    to that branch.
    """
    now = datetime.now(timezone.utc)
    duration = timedelta(minutes=expires_minutes if expires_minutes is not None else ACCESS_TOKEN_EXPIRES_MINUTES)
    exp = now + duration

    emp_uuid = UUID(str(employee_id))
    rest_uuid = UUID(str(restaurant_id))

    if permissions is None:
        permissions = get_user_permissions(session, emp_uuid)

    if branch_ids is None and session is not None:
        try:
            emp_branches = get_employee_branches(session, emp_uuid)
            branch_ids = [b.id for b in emp_branches]
        except Exception:
            branch_ids = []

    payload = {
        "sub": str(emp_uuid),
        "restaurant_id": str(rest_uuid),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "permissions": permissions,
    }

    if device_id:
        payload["device_id"] = str(device_id)
        if device_type:
            payload["device_type"] = str(device_type)

    if target_branch_id:
        t_id = str(target_branch_id)
        payload["branch_id"] = t_id
        # When bound to a specific terminal/branch, lock the active context to that branch
        payload["branch_ids"] = [t_id]
    elif branch_ids:
        b_list = [str(b) for b in branch_ids]
        payload["branch_id"] = b_list[0]
        payload["branch_ids"] = b_list
    else:
        payload["branch_id"] = None
        payload["branch_ids"] = []

    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGO)


def create_refresh_token(
    employee_id: UUID | str | None = None,
    restaurant_id: UUID | str | None = None,
    session: Session | None = None,
    expires_days: int | None = None,
    *args,
    **kwargs,
) -> str:
    """
    Creates a signed JWT refresh token.
    Supports signatures:
      create_refresh_token(employee_id=..., restaurant_id=...)
      create_refresh_token(session, employee_id, restaurant_id)
      create_refresh_token(employee_id, restaurant_id)
    Refresh tokens contain only identity and expiration claims; they do not carry permissions.
    """
    if isinstance(employee_id, Session):
        session = employee_id
        employee_id = restaurant_id
        restaurant_id = args[0] if args else kwargs.get("restaurant_id")

    if employee_id is None:
        employee_id = kwargs.get("employee_id")
    if restaurant_id is None:
        restaurant_id = kwargs.get("restaurant_id")

    emp_uuid = UUID(str(employee_id))
    rest_uuid = UUID(str(restaurant_id))

    now = datetime.now(timezone.utc)
    duration = timedelta(days=expires_days if expires_days is not None else REFRESH_TOKEN_EXPIRES_DAYS)
    exp = now + duration

    payload = {
        "sub": str(emp_uuid),
        "restaurant_id": str(rest_uuid),
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGO)


def create_device_access_token(
    device_id: UUID | str,
    restaurant_id: UUID | str,
    device_type: DeviceType | str,
    branch_id: UUID | str | None = None,
    expires_days: int | None = None,
) -> str:
    """
    Creates a signed JWT access token for an authenticated restaurant device.
    Uses 'access' type for downstream compatibility while restricting permissions strictly
    to the device type's role (e.g. KDS gets kitchen permissions, POS gets order/payment permissions).
    """
    dev_uuid = UUID(str(device_id))
    rest_uuid = UUID(str(restaurant_id))
    dtype = device_type if isinstance(device_type, DeviceType) else DeviceType(str(device_type))

    now = datetime.now(timezone.utc)
    duration = timedelta(days=expires_days if expires_days is not None else DEVICE_TOKEN_EXPIRES_DAYS)
    exp = now + duration

    permissions = get_device_permissions(dtype)

    payload = {
        "sub": str(dev_uuid),
        "restaurant_id": str(rest_uuid),
        "branch_id": str(branch_id) if branch_id else None,
        "branch_ids": [str(branch_id)] if branch_id else [],
        "type": "access",
        "is_device": True,
        "device_id": str(dev_uuid),
        "device_type": dtype.value,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "permissions": permissions,
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGO)


def decode_token(token: str) -> dict:
    """
    Decodes and validates JWT signature, algorithm, expiration, and essential claims.
    """
    if not token or not isinstance(token, str):
        raise ValueError("Invalid token: token must be a non-empty string")

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGO],
            options={"require": ["exp", "iat", "sub", "type", "restaurant_id"]},
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("JWT token expired")
    except jwt.MissingRequiredClaimError as e:
        raise ValueError(f"Token missing required claim: {e.claim}")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token")

    if not isinstance(payload, dict):
        raise ValueError("Invalid token payload")

    # Validate UUID formats
    sub = payload.get("sub")
    if not sub:
        raise ValueError("Token missing required claim: sub")
    try:
        UUID(str(sub))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid UUID in sub claim")

    restaurant_id = payload.get("restaurant_id")
    if not restaurant_id:
        raise ValueError("Token missing required claim: restaurant_id")
    try:
        UUID(str(restaurant_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid UUID in restaurant_id claim")

    return payload


def verify_access_token(token: str) -> dict:
    """
    Validates an access token and confirms its type is 'access'.
    """
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise ValueError("Invalid token type: expected access token")
    if "permissions" not in payload or not isinstance(payload["permissions"], list):
        payload["permissions"] = []
    return payload


def verify_refresh_token(token: str) -> dict:
    """
    Validates a refresh token and confirms its type is 'refresh'.
    """
    payload = decode_token(token)
    if payload.get("type") != "refresh":
        raise ValueError("Invalid token type: expected refresh token")
    return payload


# Standard alias across PrimeServe microservices
verify_decode_token = verify_access_token
