"""Store keeper login (BR-01). Legacy: StoreKeeperManager.login.

Passwords are checked against a salted hash (DS-06), never plain text.
"""
from typing import Optional

from app.errors import BusinessRuleError, ValidationError
from app.models import StoreKeeper
from app.repositories import StoreKeeperRepository
from app.security import hash_password, verify_password


class AuthService:
    def __init__(self, keepers: StoreKeeperRepository):
        self.keepers = keepers

    def login(self, username: str, password: str) -> Optional[StoreKeeper]:
        """Returns the store keeper, or None if the name or password is wrong.
        The name must match exactly (same as legacy, which used a HashMap)."""
        keeper = self.keepers.get_by_username(username or "")
        if keeper is None or not verify_password(keeper.password_hash, password or ""):
            return None
        return keeper

    def add_store_keeper(self, username: str, password: str) -> StoreKeeper:
        username = (username or "").strip()
        if not username or not password:
            raise ValidationError("Username and password are required.")
        if self.keepers.get_by_username(username):
            raise BusinessRuleError(f"Store keeper {username} already exists.")
        return self.keepers.add(StoreKeeper(username=username, password_hash=hash_password(password)))
