import uuid

import jwt

from app.tokens import ACCESS_TOKEN_MINUTES, REFRESH_TOKEN_DAYS, create_access_token, create_refresh_token, decode_token
from app.utils import new_id
from tests.helpers import login, register_user


def claims_of(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})  # only to look at it; S1 itself always verifies


def test_the_access_token_has_the_shape_the_contract_describes():
    user_id = new_id()
    token = create_access_token(user_id, token_version=2)

    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = claims_of(token)
    assert set(claims) == {"iss", "aud", "sub", "type", "ver", "iat", "exp"}  # no role
    assert (claims["iss"], claims["aud"]) == ("labbank-s1", "labbank")
    assert claims["sub"] == user_id
    assert uuid.UUID(claims["sub"]).version == 7
    assert (claims["type"], claims["ver"]) == ("access", 2)
    assert claims["exp"] - claims["iat"] == ACCESS_TOKEN_MINUTES * 60


def test_the_refresh_token_has_the_same_shape_with_its_own_type_and_lifetime():
    claims = claims_of(create_refresh_token(new_id()))
    assert set(claims) == {"iss", "aud", "sub", "type", "ver", "iat", "exp", "jti"}  # jti: it works only once
    assert claims["type"] == "refresh"
    assert claims["exp"] - claims["iat"] == REFRESH_TOKEN_DAYS * 24 * 3600


def test_the_token_of_a_real_login_carries_the_id_of_the_user(client):
    user = register_user(client)
    claims = claims_of(login(client).json()["access_token"])
    assert claims["sub"] == user["id"]


def test_only_the_secret_of_s1_makes_a_valid_token():
    forged = jwt.encode({"sub": new_id(), "type": "access", "ver": 0, "exp": 4102444800}, "x" * 32, algorithm="HS256")
    try:
        decode_token(forged)
    except jwt.InvalidTokenError:
        return
    raise AssertionError("a token signed with another secret was accepted")
