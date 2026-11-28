from app.core.security import create_access_token, decode_access_token, get_password_hash, verify_password


def test_password_hash_is_salted_and_verifiable():
    first = get_password_hash("correct horse battery staple")
    second = get_password_hash("correct horse battery staple")
    assert first != second
    assert verify_password("correct horse battery staple", first)
    assert not verify_password("wrong password", first)


def test_access_token_round_trip():
    token = create_access_token("user-123")
    assert decode_access_token(token)["sub"] == "user-123"
    assert decode_access_token("not-a-token") is None
