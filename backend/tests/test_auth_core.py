"""Unit tests for ``app.core.security`` and the authentication settings.

These need no database.
"""

import base64
import json
from datetime import timedelta
from pathlib import Path

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import (
    DEV_JWT_SECRET,
    INSECURE_JWT_SECRET_MARKER,
    INSECURE_JWT_SECRETS,
    MIN_JWT_SECRET_LENGTH,
    Settings,
)
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    get_dummy_hash,
    hash_password,
    verify_password,
)

STRONG_SECRET = "s3cr3t-" + "k" * 64  # long enough for HS256/384/512
OTHER_SECRET = "an-entirely-different-secret-" + "z" * 40


def make_settings(**overrides) -> Settings:
    """Settings independent of any real .env file or environment variables."""
    values = {"jwt_secret_key": STRONG_SECRET}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _b64(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


# --------------------------------------------------------------------------
# Password hashing
# --------------------------------------------------------------------------


def test_hash_is_argon2id_and_not_the_password():
    password = "my-plain-password-1"
    hashed = hash_password(password)

    assert hashed != password
    assert password not in hashed
    assert hashed.startswith("$argon2id$")
    assert len(hashed) < 255  # fits users.password_hash


def test_correct_password_verifies_and_wrong_one_does_not():
    hashed = hash_password("right-password-1")

    assert verify_password("right-password-1", hashed) is True
    assert verify_password("wrong-password-1", hashed) is False
    assert verify_password("RIGHT-PASSWORD-1", hashed) is False
    assert verify_password("right-password-1 ", hashed) is False


def test_same_password_produces_different_hashes():
    """Each hash has its own random salt."""
    first, second = hash_password("shared-password-1"), hash_password("shared-password-1")

    assert first != second
    assert verify_password("shared-password-1", first)
    assert verify_password("shared-password-1", second)


@pytest.mark.parametrize("password", ["pässwörd-日本語-🔐", "x" * 128, "with spaces  and\ttabs"])
def test_unusual_passwords_round_trip(password):
    assert verify_password(password, hash_password(password)) is True


@pytest.mark.parametrize(
    "stored",
    [None, "", "not-a-hash", "$2b$12$abcdefghijklmnopqrstuuABCDEFGHIJKLMNOPQRSTUVWXYZ012345"],
    ids=["none", "empty", "garbage", "foreign-format"],
)
def test_missing_or_corrupt_stored_hash_never_raises_and_never_verifies(stored):
    assert verify_password("anything", stored) is False


def test_dummy_hash_is_a_real_stable_hash():
    dummy = get_dummy_hash()

    assert dummy == get_dummy_hash()  # cached: computed once
    assert dummy.startswith("$argon2id$")
    assert verify_password("some-guess", dummy) is False


# --------------------------------------------------------------------------
# JWT creation
# --------------------------------------------------------------------------


def test_token_contains_only_the_expected_claims():
    settings = make_settings()
    token = create_access_token(42, settings=settings)

    claims = jwt.decode(token, STRONG_SECRET, algorithms=["HS256"])

    assert set(claims) == {"sub", "iat", "exp"}
    assert claims["sub"] == "42"  # a string, per the JWT spec
    assert isinstance(claims["iat"], int) and isinstance(claims["exp"], int)


def test_token_lifetime_follows_configuration():
    settings = make_settings(jwt_access_token_expire_minutes=7)
    claims = jwt.decode(
        create_access_token(1, settings=settings), STRONG_SECRET, algorithms=["HS256"]
    )

    assert claims["exp"] - claims["iat"] == 7 * 60


def test_token_lifetime_can_be_overridden_per_call():
    claims = jwt.decode(
        create_access_token(1, expires_delta=timedelta(seconds=90), settings=make_settings()),
        STRONG_SECRET,
        algorithms=["HS256"],
    )
    assert claims["exp"] - claims["iat"] == 90


def test_token_uses_configured_algorithm_and_secret():
    settings = make_settings(jwt_algorithm="hs512")  # also proves normalisation
    token = create_access_token(1, settings=settings)

    assert jwt.get_unverified_header(token)["alg"] == "HS512"
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, OTHER_SECRET, algorithms=["HS512"])


@pytest.mark.parametrize("subject", [7, "7"])
def test_subject_may_be_given_as_int_or_str(subject):
    token = create_access_token(subject, settings=make_settings())
    assert decode_access_token(token, settings=make_settings())["sub"] == "7"


# --------------------------------------------------------------------------
# JWT verification
# --------------------------------------------------------------------------


def test_valid_token_round_trips():
    settings = make_settings()
    claims = decode_access_token(create_access_token(5, settings=settings), settings=settings)
    assert claims["sub"] == "5"


def test_expired_token_is_rejected():
    settings = make_settings()
    token = create_access_token(1, expires_delta=timedelta(seconds=-1), settings=settings)

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=settings)


def test_token_signed_with_another_secret_is_rejected():
    forged = create_access_token(1, settings=make_settings(jwt_secret_key=OTHER_SECRET))

    with pytest.raises(InvalidTokenError):
        decode_access_token(forged, settings=make_settings())


def test_tampered_payload_is_rejected():
    """Change the user id inside a genuine token but keep the old signature."""
    settings = make_settings()
    header, _payload, signature = create_access_token(1, settings=settings).split(".")
    forged_payload = _b64({"sub": "2", "iat": 1, "exp": 9_999_999_999})

    with pytest.raises(InvalidTokenError):
        decode_access_token(f"{header}.{forged_payload}.{signature}", settings=settings)


def test_alg_none_token_is_rejected():
    unsigned = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': '1', 'exp': 9_999_999_999})}."

    with pytest.raises(InvalidTokenError):
        decode_access_token(unsigned, settings=make_settings())


def test_token_using_a_different_hmac_algorithm_is_rejected():
    """The accepted algorithm is pinned; a valid signature under HS512 is not enough."""
    token = jwt.encode({"sub": "1", "exp": 9_999_999_999}, STRONG_SECRET, algorithm="HS512")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=make_settings(jwt_algorithm="HS256"))


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "1"},
        {"exp": 9_999_999_999},
        {"sub": "1", "exp": "soon"},
        {"sub": 1, "exp": 9_999_999_999},
    ],
    ids=["no-exp", "no-sub", "non-numeric-exp", "non-string-sub"],
)
def test_token_missing_or_with_bad_required_claims_is_rejected(claims):
    token = jwt.encode(claims, STRONG_SECRET, algorithm="HS256")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=make_settings())


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c", "....", "Bearer x", " ", "é.é.é"])
def test_malformed_tokens_are_rejected(garbage):
    with pytest.raises(InvalidTokenError):
        decode_access_token(garbage, settings=make_settings())


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------


def test_development_defaults(monkeypatch):
    for name in ("JWT_SECRET_KEY", "JWT_ALGORITHM", "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None)

    assert settings.is_development
    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_access_token_expire_minutes == 30
    assert settings.jwt_secret_key.get_secret_value() == DEV_JWT_SECRET
    # long enough for every supported algorithm, so no short-key warnings
    assert len(DEV_JWT_SECRET) >= max(MIN_JWT_SECRET_LENGTH.values())


def test_settings_are_read_from_environment_variables(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", STRONG_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS384")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "5")
    settings = Settings(_env_file=None)

    assert settings.jwt_secret_key.get_secret_value() == STRONG_SECRET
    assert settings.jwt_algorithm == "HS384"
    assert settings.jwt_access_token_expire_minutes == 5


def test_secret_never_appears_in_repr_or_str():
    settings = make_settings()

    assert STRONG_SECRET not in repr(settings)
    assert STRONG_SECRET not in str(settings)
    assert STRONG_SECRET not in repr(settings.jwt_secret_key)


@pytest.mark.parametrize("environment", ["production", "staging", "PRODUCTION", "test"])
def test_non_development_refuses_placeholder_secrets(environment):
    for placeholder in INSECURE_JWT_SECRETS:
        with pytest.raises(ValidationError):
            make_settings(environment=environment, jwt_secret_key=placeholder)


def test_non_development_refuses_the_default_when_no_secret_is_supplied(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")


@pytest.mark.parametrize("algorithm, minimum", sorted(MIN_JWT_SECRET_LENGTH.items()))
def test_non_development_secret_must_be_long_enough_for_the_algorithm(algorithm, minimum):
    with pytest.raises(ValidationError):
        make_settings(
            environment="production", jwt_algorithm=algorithm, jwt_secret_key="x" * (minimum - 1)
        )

    ok = make_settings(
        environment="production", jwt_algorithm=algorithm, jwt_secret_key="x" * minimum
    )
    assert not ok.is_development


def test_hs256_minimum_is_32_and_hs512_minimum_is_64():
    assert MIN_JWT_SECRET_LENGTH["HS256"] == 32
    assert MIN_JWT_SECRET_LENGTH["HS512"] == 64


def test_rejected_secret_is_not_leaked_in_the_error_message():
    canary = "canary-secret-that-is-too-short"  # 30 chars < 32
    with pytest.raises(ValidationError) as excinfo:
        make_settings(environment="production", jwt_secret_key=canary)

    assert canary not in str(excinfo.value)
    assert canary not in repr(excinfo.value)


@pytest.mark.parametrize("algorithm", ["none", "NONE", "RS256", "ES256", "", "HS1"])
def test_unsupported_algorithms_are_rejected(algorithm):
    with pytest.raises(ValidationError):
        make_settings(jwt_algorithm=algorithm)


@pytest.mark.parametrize("minutes", [0, -1, -60])
def test_non_positive_token_lifetime_is_rejected(minutes):
    with pytest.raises(ValidationError):
        make_settings(jwt_access_token_expire_minutes=minutes)


def test_env_example_documents_the_variables_and_ships_no_usable_secret():
    example = (Path(__file__).resolve().parents[1] / ".env.example").read_text()
    values = dict(
        line.split("=", 1)
        for line in example.splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    )

    assert {"JWT_SECRET_KEY", "JWT_ALGORITHM", "JWT_ACCESS_TOKEN_EXPIRE_MINUTES"} <= set(values)
    # The example secret must be a placeholder the app refuses in production.
    assert values["JWT_SECRET_KEY"].strip() in INSECURE_JWT_SECRETS
    # ... and copying the whole file must yield a valid development configuration.
    Settings(_env_file=None, **{k.lower(): v.strip() for k, v in values.items()})


@pytest.mark.parametrize(
    "secret",
    [
        "dev-only-insecure-jwt-secret-do-not-use-in-production",  # older 53-char spelling
        "dev-only-insecure-" + "x" * 80,  # long, but still a dev placeholder
        "prefix-" + INSECURE_JWT_SECRET_MARKER + "-suffix-" + "y" * 40,
    ],
)
def test_any_development_placeholder_is_refused_outside_development(secret):
    with pytest.raises(ValidationError):
        make_settings(environment="production", jwt_secret_key=secret)


def test_docker_compose_default_secret_is_the_refused_development_placeholder():
    """The secret compose falls back to must be one production refuses.

    Guards against the two copies drifting apart (they once did: the compose
    default was not in the rejected set, so production could boot with it).
    """
    compose = Path(__file__).resolve().parents[2] / "docker-compose.yml"
    if not compose.exists():  # e.g. inside the backend container, which mounts only ./backend
        pytest.skip("docker-compose.yml is not visible from here")

    import re

    match = re.search(r"JWT_SECRET_KEY:\s*\$\{JWT_SECRET_KEY:-([^}]+)\}", compose.read_text())
    assert match, "compose file no longer passes JWT_SECRET_KEY through"

    default = match.group(1)
    assert default == DEV_JWT_SECRET
    with pytest.raises(ValidationError):
        make_settings(environment="production", jwt_secret_key=default)
