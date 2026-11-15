from uuid import UUID
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from .utils import v_and_d

bearer_scheme = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = v_and_d(token)
    except (jwt.PyJWTError, ValueError, Exception):
        raise credentials_exception

    employee_id = payload.get("sub")
    if employee_id is None or payload.get("type") != "access":
        raise credentials_exception

    if "restaurant_id" in payload:
        try:
            payload["restaurant_id"] = UUID(str(payload["restaurant_id"]))
        except (ValueError, TypeError):
            pass

    raw_branch_id = payload.get("branch_id")
    if raw_branch_id:
        try:
            payload["branch_id"] = UUID(str(raw_branch_id))
        except (ValueError, TypeError):
            payload["branch_id"] = None
    else:
        payload["branch_id"] = None

    return payload


def require_permission(permission: str):
    def dependency(current_user=Depends(get_current_user)):
        if permission not in current_user.get("permissions", []):
            raise HTTPException(
                status_code=403,
                detail="Permission denied"
            )
        return current_user
    
    return dependency
