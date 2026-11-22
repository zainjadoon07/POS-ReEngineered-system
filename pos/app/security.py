"""Password hashing (fixes DS-06: plain-text passwords in Storekeepers.dat)."""
from werkzeug.security import check_password_hash, generate_password_hash

# Strong (slow on purpose) by default. Tests switch to a fast method.
HASH_METHOD = "scrypt"


def hash_password(password: str) -> str:
    return generate_password_hash(password, method=HASH_METHOD)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)
