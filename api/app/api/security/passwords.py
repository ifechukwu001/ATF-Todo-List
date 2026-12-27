"""Password hashing and verification helpers."""

from pwdlib import PasswordHash
from asyncer import asyncify
from pwdlib.exceptions import PwdlibError

_hasher = PasswordHash.recommended()


async def hash_password(password: str) -> str:
    """Hash a password with Argon2id without blocking the event loop."""
    return await asyncify(_hasher.hash)(password)


async def verify_password(password: str, password_hash: str) -> tuple[bool, str | None]:
    """Verify a password and report a replacement hash when parameters changed."""
    try:
        return await asyncify(_hasher.verify_and_update)(password, password_hash)
    except PwdlibError, ValueError:
        return False, None
