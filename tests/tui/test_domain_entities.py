from dataclasses import FrozenInstanceError

import pytest
from typeguard import TypeCheckError
from valid8 import ValidationError

from tui.domain import (
    AuthSession,
    Match,
    Pitch,
    PlayerProfile,
    RegistrationInfo,
    UserInfo,
)


def _valid_pitch_dict() -> dict:
    return {
        "id": 1,
        "name": "Campo Nord",
        "team_size": 5,
        "max_players": 10,
        "price_per_player": 6,
        "available": True,
    }


def _valid_player_dict() -> dict:
    return {
        "id": 7,
        "username": "mario_rossi",
        "name": "Mario Rossi",
        "active": True,
    }


def _valid_registration_dict() -> dict:
    return {
        "id": 12,
        "match": 3,
        "player": 7,
        "player_name": "Mario Rossi",
        "created_at": "2026-12-09T18:00:00Z",
    }


def _valid_match_dict(is_full: bool = False) -> dict:
    return {
        "id": 3,
        "pitch": 1,
        "organizer": 2,
        "organizer_username": "luca_bianchi",
        "scheduled_at": "2026-12-10T20:00:00+01:00",
        "price_per_player": 6,
        "is_full": is_full,
        "registrations": [_valid_registration_dict()],
        "created_at": "2026-12-09T17:00:00Z",
    }


def test_pitch_from_api_and_immutability():
    pitch = Pitch.from_api(_valid_pitch_dict())
    assert int(pitch.id) == 1
    assert str(pitch.name) == "Campo Nord"
    assert pitch.max_players == 10
    assert str(pitch.price_per_player) == "6 €"
    assert pitch.available is True

    with pytest.raises(FrozenInstanceError):
        pitch.available = False  # type: ignore[misc]

    # Without optional max_players key is also valid
    data_no_max = _valid_pitch_dict()
    del data_no_max["max_players"]
    assert Pitch.from_api(data_no_max).max_players == 10


def test_pitch_rejects_corrupted_payloads():
    with pytest.raises(ValidationError):
        Pitch.from_api(["not", "a", "dict"])

    missing_name = _valid_pitch_dict()
    del missing_name["name"]
    with pytest.raises(ValidationError):
        Pitch.from_api(missing_name)

    bad_bool = _valid_pitch_dict()
    bad_bool["available"] = "yes"
    with pytest.raises(ValidationError):
        Pitch.from_api(bad_bool)

    mismatched_max = _valid_pitch_dict()
    mismatched_max["max_players"] = 14
    with pytest.raises(ValidationError):
        Pitch.from_api(mismatched_max)

    bad_price = _valid_pitch_dict()
    bad_price["price_per_player"] = 99
    with pytest.raises(ValidationError):
        Pitch.from_api(bad_price)


def test_player_profile_and_user_info_from_api():
    player = PlayerProfile.from_api(_valid_player_dict())
    assert int(player.id) == 7
    assert str(player.username) == "mario_rossi"
    assert str(player.name) == "Mario Rossi"
    assert player.active is True

    user = UserInfo.from_api(
        {
            "id": 2,
            "username": "mario_rossi",
            "email": "mario@example.com",
            "is_staff": False,
            "player": _valid_player_dict(),
        }
    )
    assert str(user.email) == "mario@example.com"
    assert user.is_staff is False
    assert user.player == player

    staff_user = UserInfo.from_api(
        {
            "id": 1,
            "username": "gestore_campo",
            "email": "",
            "is_staff": True,
            "player": None,
        }
    )
    assert staff_user.email is None
    assert staff_user.is_staff is True
    assert staff_user.player is None


def test_registration_match_and_auth_session_from_api():
    reg = RegistrationInfo.from_api(_valid_registration_dict())
    assert int(reg.match_id) == 3
    assert int(reg.player_id) == 7

    waiting_match = Match.from_api(_valid_match_dict(is_full=False))
    assert waiting_match.status_label == "IN ATTESA"
    assert waiting_match.registered_count == 1
    assert isinstance(waiting_match.registrations, tuple)
    assert waiting_match.registrations[0] == reg

    confirmed_match = Match.from_api(_valid_match_dict(is_full=True))
    assert confirmed_match.status_label == "CONFERMATO"

    session = AuthSession.from_api(
        {
            "token": "abc123def456ghi789",
            "user": {
                "id": 2,
                "username": "mario_rossi",
                "email": "mario@example.com",
                "is_staff": False,
                "player": _valid_player_dict(),
            },
        }
    )
    assert session.token.header_value() == "Token abc123def456ghi789"
    assert str(session.user.username) == "mario_rossi"


def test_match_rejects_corrupted_server_data():
    bad_regs_type = _valid_match_dict()
    bad_regs_type["registrations"] = "invalid"
    with pytest.raises(ValidationError):
        Match.from_api(bad_regs_type)

    bad_slot = _valid_match_dict()
    bad_slot["scheduled_at"] = "2026-12-10T18:30:00"
    with pytest.raises(ValidationError):
        Match.from_api(bad_slot)

    bad_full = _valid_match_dict()
    bad_full["is_full"] = 1
    with pytest.raises(ValidationError):
        Match.from_api(bad_full)

    with pytest.raises(TypeCheckError):
        Match(
            id=1,  # type: ignore[arg-type]
            pitch_id=Pitch.from_api(_valid_pitch_dict()).id,
            organizer_id=Pitch.from_api(_valid_pitch_dict()).id,
            organizer_username=PlayerProfile.from_api(_valid_player_dict()).username,
            slot=Match.from_api(_valid_match_dict()).slot,
            price_per_player=Pitch.from_api(_valid_pitch_dict()).price_per_player,
            is_full=False,
        )
