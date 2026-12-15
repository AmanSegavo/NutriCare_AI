import pytest

from frontend.authentication import (
    hash_password,
    normalize_username,
    validate_password,
    verify_password,
)


def test_username_is_normalized_and_restricted_to_safe_characters():
    assert normalize_username("  Aman.Assegaf  ") == "aman.assegaf"

    with pytest.raises(ValueError, match="Username harus"):
        normalize_username("aman@example.com")


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_password_length_is_validated(password):
    with pytest.raises(ValueError, match="Password harus berisi"):
        validate_password(password)


def test_password_hash_is_salted_and_verifies_without_storing_plaintext():
    password = "NutriCare-test-password-2026"
    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert password not in first_hash
    assert first_hash != second_hash
    assert verify_password(password, first_hash)
    assert not verify_password("incorrect-password", first_hash)


def test_password_verification_rejects_malformed_hash():
    assert not verify_password("anything", "not-a-password-hash")
