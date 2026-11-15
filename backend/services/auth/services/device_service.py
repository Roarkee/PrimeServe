from datetime import datetime, timezone
import hashlib
import secrets
from uuid import UUID
from sqlmodel import Session, select

from ..models import Branch, BranchStatus, Device, DeviceStatus, DeviceType
from ..schemas import DeviceRegisterRequest, DeviceUpdateRequest
from ..security.jwt_utils import create_device_access_token


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def generate_device_key() -> str:
    return f"ps_dev_{secrets.token_urlsafe(32)}"


def register_device(
    session: Session,
    restaurant_id: UUID,
    data: DeviceRegisterRequest,
    registered_by: UUID,
) -> tuple[Device, str]:
    """
    Registers a new restaurant device (POS, KDS, Cashier).
    Generates a secure API key and stores its hash.
    Returns the device record and the raw API key (returned only once).
    """
    identifier = data.device_identifier.strip()

    # Verify device identifier uniqueness within this restaurant
    existing = session.exec(
        select(Device).where(
            Device.restaurant_id == restaurant_id,
            Device.device_identifier == identifier,
        )
    ).first()
    if existing:
        raise ValueError("A device with this identifier already exists for your restaurant")

    # For fixed terminals (POS, KDS, Cashier), branch_id is strictly required
    if data.device_type in [DeviceType.POS, DeviceType.KDS, DeviceType.CASHIER]:
        if data.branch_id is None:
            raise ValueError(f"branch_id is required when registering a {data.device_type.value} terminal")

    # If branch_id provided, verify branch exists and belongs to this restaurant
    if data.branch_id is not None:
        branch = session.exec(
            select(Branch).where(
                Branch.id == data.branch_id,
                Branch.restaurant_id == restaurant_id,
            )
        ).first()
        if not branch:
            raise ValueError("Selected branch does not belong to your restaurant")
        if branch.status != BranchStatus.ACTIVE:
            raise ValueError("Cannot assign device to an inactive branch")

    raw_key = generate_device_key()
    device = Device(
        restaurant_id=restaurant_id,
        branch_id=data.branch_id,
        name=data.name.strip(),
        device_type=data.device_type,
        device_identifier=identifier,
        api_key_hash=hash_key(raw_key),
        status=DeviceStatus.ACTIVE,
        registered_by=registered_by,
    )

    session.add(device)
    session.commit()
    session.refresh(device)

    return device, raw_key


def list_devices(
    session: Session,
    restaurant_id: UUID,
    branch_id: UUID | None = None,
) -> list[Device]:
    """
    Lists devices belonging to the restaurant, optionally filtered by branch.
    """
    query = select(Device).where(Device.restaurant_id == restaurant_id)
    if branch_id is not None:
        query = query.where(Device.branch_id == branch_id)
    return list(session.exec(query.order_by(Device.created_at.desc())).all())


def get_device(session: Session, device_id: UUID, restaurant_id: UUID) -> Device | None:
    """
    Retrieves device details verifying ownership by the caller's restaurant.
    """
    return session.exec(
        select(Device).where(
            Device.id == device_id,
            Device.restaurant_id == restaurant_id,
        )
    ).first()


def update_device(
    session: Session,
    device_id: UUID,
    restaurant_id: UUID,
    data: DeviceUpdateRequest,
) -> Device:
    """
    Updates device name or branch assignment.
    """
    device = get_device(session, device_id, restaurant_id)
    if not device:
        raise ValueError("Device not found")

    if data.name is not None:
        device.name = data.name.strip()

    if data.branch_id is not None:
        branch = session.exec(
            select(Branch).where(
                Branch.id == data.branch_id,
                Branch.restaurant_id == restaurant_id,
            )
        ).first()
        if not branch:
            raise ValueError("Selected branch does not belong to your restaurant")
        if branch.status != BranchStatus.ACTIVE:
            raise ValueError("Cannot assign device to an inactive branch")
        device.branch_id = data.branch_id

    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def update_device_status(
    session: Session,
    device_id: UUID,
    restaurant_id: UUID,
    status: DeviceStatus,
) -> Device:
    """
    Activates or deactivates a device.
    """
    device = get_device(session, device_id, restaurant_id)
    if not device:
        raise ValueError("Device not found")

    if device.status == DeviceStatus.REVOKED:
        raise ValueError("Cannot change status of a revoked device")

    device.status = status
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def revoke_device(session: Session, device_id: UUID, restaurant_id: UUID) -> Device:
    """
    Permanently revokes a device. Revoked devices cannot authenticate or be reactivated.
    """
    device = get_device(session, device_id, restaurant_id)
    if not device:
        raise ValueError("Device not found")

    device.status = DeviceStatus.REVOKED
    device.revoked_at = datetime.now(timezone.utc)
    session.add(device)
    session.commit()
    session.refresh(device)
    return device


def authenticate_device(
    session: Session,
    api_key: str,
    device_identifier: str | None = None,
    device_id: UUID | None = None,
) -> tuple[Device, str]:
    """
    Verifies device credentials (identifier or device_id, and raw API key).
    Updates last_seen_at and issues a scoped JWT access token.
    """
    if device_id:
        device = session.exec(select(Device).where(Device.id == device_id)).first()
    elif device_identifier:
        device = session.exec(
            select(Device).where(Device.device_identifier == device_identifier.strip())
        ).first()
    else:
        raise ValueError("Either device_id or device_identifier must be provided")

    if not device:
        raise ValueError("Invalid device credentials")

    if device.status != DeviceStatus.ACTIVE:
        raise ValueError("Device is not active")

    if hash_key(api_key.strip()) != device.api_key_hash:
        raise ValueError("Invalid device credentials")

    now = datetime.now(timezone.utc)
    device.last_seen_at = now
    session.add(device)
    session.commit()
    session.refresh(device)

    token = create_device_access_token(
        device_id=device.id,
        restaurant_id=device.restaurant_id,
        device_type=device.device_type,
        branch_id=device.branch_id,
    )

    return device, token
