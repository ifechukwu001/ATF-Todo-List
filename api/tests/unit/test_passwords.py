# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportMissingParameterType=false, reportMissingTypeArgument=false
"""Password hashing tests."""

import pytest
from app.api.security.passwords import hash_password, verify_password

PASSWORD = "correct horse battery staple"


async def test_hash_is_argon2id_and_verifies() -> None:
    hashed = await hash_password(PASSWORD)

    assert hashed.startswith("$argon2id$")
    assert PASSWORD not in hashed
    valid, updated = await verify_password(PASSWORD, hashed)
    assert valid is True
    assert updated is None


async def test_wrong_password_does_not_verify() -> None:
    hashed = await hash_password(PASSWORD)

    valid, updated = await verify_password("wrong password", hashed)

    assert valid is False
    assert updated is None


async def test_same_password_produces_different_hashes() -> None:
    first = await hash_password(PASSWORD)
    second = await hash_password(PASSWORD)

    assert first != second


@pytest.mark.parametrize("malformed", ["", "not-a-hash", "$argon2id$broken"])
async def test_malformed_hash_is_rejected_without_raising(malformed: str) -> None:
    valid, updated = await verify_password(PASSWORD, malformed)

    assert valid is False
    assert updated is None
