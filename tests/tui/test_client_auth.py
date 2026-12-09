from unittest.mock import Mock

import pytest
import requests
from typeguard import TypeCheckError
from valid8 import ValidationError

from tui.client import ApiClient, ApiError
from tui.domain import AuthToken, Email, EntityName, Password, Username


def _make_response(status_code: int, json_data=None, json_error: bool = False) -> Mock:
    response = Mock()
    response.status_code = status_code
    if json_error:
        response.json.side_effect = ValueError("not json")
    else:
        response.json.return_value = json_data
    return response


def _session_payload(token: str = "tok_1234567890abcdef") -> dict:
    return {
        "token": token,
        "user": {
            "id": 2,
            "username": "mario_rossi",
            "email": "mario@example.com",
            "is_staff": False,
            "player": {
                "id": 7,
                "username": "mario_rossi",
                "name": "Mario Rossi",
                "active": True,
            },
        },
    }


def test_api_client_config_validation():
    client = ApiClient(base_url="http://localhost:8000/api/", timeout=10)
    assert client.base_url == "http://localhost:8000/api"
    assert client.has_token is False

    for bad_url in ("", "ftp://localhost:8000", "http://bad host"):
        with pytest.raises(ValidationError):
            ApiClient(base_url=bad_url)

    for bad_timeout in (0.1, 61.0):
        with pytest.raises(ValidationError):
            ApiClient(timeout=bad_timeout)

    with pytest.raises(TypeCheckError):
        ApiClient(timeout=True)  # type: ignore[arg-type]


def test_register_and_login_consume_password_and_store_token():
    session_mock = Mock(spec=requests.Session)
    session_mock.request.return_value = _make_response(201, _session_payload())
    client = ApiClient(session=session_mock)

    pwd_reg = Password.for_registration("Secur3Pass!")
    auth_session = client.register(
        username=Username("mario_rossi"),
        email=Email("mario@example.com"),
        password=pwd_reg,
        name=EntityName("Mario Rossi"),
    )
    assert pwd_reg.is_consumed is True
    assert client.has_token is True
    assert str(auth_session.user.username) == "mario_rossi"
    call_kwargs = session_mock.request.call_args.kwargs
    assert call_kwargs["method"] == "POST"
    assert call_kwargs["url"] == "http://localhost:8000/api/auth/register/"
    assert "Authorization" not in call_kwargs["headers"]
    assert call_kwargs["json"]["name"] == "Mario Rossi"
    assert call_kwargs["timeout"] == 8.0

    # Without optional name + login
    session_mock.request.return_value = _make_response(200, _session_payload("tok_abcdef1234567890"))
    pwd_reg_no_name = Password.for_registration("Secur3Pass!")
    client.register(Username("mario_rossi"), Email("mario@example.com"), pwd_reg_no_name)
    assert "name" not in session_mock.request.call_args.kwargs["json"]

    pwd_login = Password("Secur3Pass!")
    client.set_token(None)
    logged = client.login(Username("mario_rossi"), pwd_login)
    assert pwd_login.is_consumed is True
    assert client.has_token is True
    assert logged.token.header_value() == "Token tok_abcdef1234567890"


def test_get_me_and_logout_behavior():
    session_mock = Mock(spec=requests.Session)
    client = ApiClient(session=session_mock)
    client.set_token(AuthToken("tok_1234567890abcdef"))

    session_mock.request.return_value = _make_response(200, _session_payload()["user"])
    me = client.get_me()
    assert str(me.username) == "mario_rossi"
    assert session_mock.request.call_args.kwargs["headers"]["Authorization"] == "Token tok_1234567890abcdef"

    session_mock.request.return_value = _make_response(204)
    client.logout()
    assert client.has_token is False

    # Logout clears token even if backend returns 401/error
    client.set_token(AuthToken("tok_1234567890abcdef"))
    session_mock.request.return_value = _make_response(401, {"detail": "Invalid token."})
    with pytest.raises(ApiError) as exc_info:
        client.logout()
    assert exc_info.value.status_code == 401
    assert client.has_token is False

    # Calling logout without token is a clean no-op
    client.logout()


@pytest.mark.parametrize(
    ("status_code", "payload", "json_error", "expected_sub"),
    [
        (400, {"detail": "Slot already booked."}, False, "Slot already booked."),
        (400, {"non_field_errors": ["Cannot join."]}, False, "Cannot join."),
        (400, {"username": ["Already exists."], "email": "Invalid email."}, False, "username: Already exists."),
        (400, ["Generic list error."], False, "Generic list error."),
        (400, {"other": 42}, False, "Request failed (HTTP 400)."),
        (400, 123, False, "Request failed (HTTP 400)."),
        (403, None, True, "Request failed (HTTP 403)."),
        (500, {"traceback": "SECRET SQL QUERY"}, False, "Internal server error."),
        (502, None, True, "Internal server error."),
    ],
)
def test_error_extraction_and_401_token_reset(status_code, payload, json_error, expected_sub):
    session_mock = Mock(spec=requests.Session)
    session_mock.request.return_value = _make_response(status_code, payload, json_error=json_error)
    client = ApiClient(session=session_mock)
    client.set_token(AuthToken("tok_1234567890abcdef"))

    with pytest.raises(ApiError) as exc_info:
        client.get_me()

    assert expected_sub in exc_info.value.message
    assert "SECRET SQL QUERY" not in exc_info.value.message
    assert client.has_token is True


def test_network_timeout_connection_error_and_corrupted_json():
    session_mock = Mock(spec=requests.Session)
    client = ApiClient(session=session_mock)
    client.set_token(AuthToken("tok_1234567890abcdef"))

    session_mock.request.side_effect = requests.Timeout("timed out")
    with pytest.raises(ApiError, match="timed out"):
        client.get_me()

    session_mock.request.side_effect = requests.ConnectionError("refused")
    with pytest.raises(ApiError, match="Unable to reach"):
        client.get_me()

    session_mock.request.side_effect = None
    session_mock.request.return_value = _make_response(200, {"broken": "user"})
    with pytest.raises(ApiError, match="Invalid data received from server"):
        client.get_me()
