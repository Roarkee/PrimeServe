from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()

# Pre-computed valid Argon2id hash for constant-time dummy verification on missing users
DUMMY_PASSWORD_HASH = password_hash.hash("dummy_constant_time_salt_password_123")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    return password_hash.verify(password, hashed_password)


def verify_dummy_password(password: str = "dummy_password") -> bool:
    """
    Verifies against a dummy hash to prevent timing attacks when an account does not exist.
    """
    try:
        return password_hash.verify(password, DUMMY_PASSWORD_HASH)
    except Exception:
        return False


def validate_password_strength(password: str) -> None:
    """
    Validates minimum password security requirements.
    """
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(password) > 128:
        raise ValueError("Password cannot exceed 128 characters")
