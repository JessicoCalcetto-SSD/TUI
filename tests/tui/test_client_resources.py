from datetime import date
from unittest.mock import Mock

import pytest
import requests
from valid8 import ValidationError

from tui.client import ApiClient, ApiError
from tui.domain import (
    AuthToken,
    EntityId,
    EntityName,
    MatchSlot,
    PricePerPlayer,
    TeamSize,
)


def _make_response(status_code: int, json_data=None) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = json_data
    return response


def _pitch_json(pitch_id: int = 1, available: bool = True) -> dict:
    return {
        "id": pitch_id,
        "name": "Campo Nord",
        "team_size": 5,
        "max_players": 10,
        "price_per_player": 6,
        "available": available,
    }


def _player_json(active: bool = True) -> dict:
    return {
        "id": 7,
        "username": "mario_rossi",
        "name": "Mario Rossi",
        "active": active,
    }


def _reg_json() -> dict:
    return {
        "id": 12,
        "match": 3,
        "player": 7,
        "player_name": "Mario Rossi",
    }


def _match_json() -> dict:
    return {
        "id": 3,
        "pitch": 1,
        "organizer": 2,
        "organizer_username": "mario_rossi",
        "scheduled_at": "2026-12-10T20:00:00+01:00",
        "price_per_player": 6,
        "is_full": False,
        "registrations": [_reg_json()],
    }


def _authed_client() -> tuple[ApiClient, Mock]:
    session_mock = Mock(spec=requests.Session)
    client = ApiClient(session=session_mock)
    client.set_token(AuthToken("tok_1234567890abcdef"))
    return client, session_mock


def test_pitch_crud_methods():
    client, session_mock = _authed_client()

    session_mock.request.return_value = _make_response(200, [_pitch_json()])
    pitches = client.list_pitches()
    assert len(pitches) == 1
    assert pitches[0].max_players == 10

    session_mock.request.return_value = _make_response(201, _pitch_json())
    created = client.create_pitch(
        EntityName("Campo Nord"),
        TeamSize(5),
        PricePerPlayer.create(6),
        available=True,
    )
    assert int(created.id) == 1

    session_mock.request.return_value = _make_response(200, _pitch_json(available=False))
    updated = client.update_pitch(
        EntityId(1),
        name=EntityName("Campo Nord"),
        team_size=TeamSize(5),
        price_per_player=PricePerPlayer.create(6),
        available=False,
    )
    assert updated.available is False

    # Partial update (e.g. toggling only availability) works, empty update rejected
    client.update_pitch(EntityId(1), available=False)
    with pytest.raises(ValidationError):
        client.update_pitch(EntityId(1))

    session_mock.request.return_value = _make_response(204)
    client.delete_pitch(EntityId(1))
    assert session_mock.request.call_args.kwargs["method"] == "DELETE"


def test_player_methods():
    client, session_mock = _authed_client()

    session_mock.request.return_value = _make_response(200, [_player_json()])
    players = client.list_players()
    assert len(players) == 1

    session_mock.request.return_value = _make_response(200, _player_json(active=False))
    toggled = client.set_player_active(EntityId(7), active=False)
    assert toggled.active is False

    session_mock.request.return_value = _make_response(204)
    client.delete_player(EntityId(7))
    assert session_mock.request.call_args.kwargs["url"].endswith("/players/7/")


def test_match_and_registration_methods():
    client, session_mock = _authed_client()

    session_mock.request.return_value = _make_response(200, [_match_json()])
    matches = client.list_matches()
    assert len(matches) == 1
    assert matches[0].status_label == "IN ATTESA"

    session_mock.request.return_value = _make_response(201, _match_json())
    created = client.create_match(EntityId(1), MatchSlot.create(date(2026, 12, 10), 20))
    assert int(created.id) == 3
    assert session_mock.request.call_args.kwargs["json"] == {
        "pitch": 1,
        "scheduled_at": "2026-12-10T20:00:00",
    }

    session_mock.request.return_value = _make_response(201, _reg_json())
    reg = client.join_match(EntityId(3))
    assert int(reg.id) == 12

    session_mock.request.return_value = _make_response(204)
    client.leave_match(EntityId(12))
    assert session_mock.request.call_args.kwargs["url"].endswith("/registrations/12/")

    client.cancel_match(EntityId(3))
    assert session_mock.request.call_args.kwargs["url"].endswith("/matches/3/")


def test_list_methods_reject_non_list_or_invalid_items():
    client, session_mock = _authed_client()

    session_mock.request.return_value = _make_response(200, {"unexpected": "object"})
    with pytest.raises(ApiError, match="Invalid data received from server"):
        client.list_pitches()

    session_mock.request.return_value = _make_response(200, [{"id": "bad"}])
    with pytest.raises(ApiError, match="Invalid data received from server"):
        client.list_matches()
