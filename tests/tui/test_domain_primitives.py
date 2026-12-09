import copy
import pickle
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta, timezone

import pytest
from typeguard import TypeCheckError
from valid8 import ValidationError

from tui.domain import (
    ROME_TZ,
    AuthToken,
    Email,
    EntityId,
    EntityName,
    MatchSlot,
    Password,
    PricePerPlayer,
    TeamSize,
    Username,
)


def test_entity_id_valid_parse_and_bounds():
    id_min = EntityId(1)
    id_max = EntityId(1_000_000_000)
    id_parsed = EntityId.parse(" 42 ")
    assert int(id_parsed) == 42
    assert str(id_parsed) == "42"
    assert id_min < id_parsed < id_max

    with pytest.raises(FrozenInstanceError):
        id_min.value = 2  # type: ignore[misc]

    for bad in (0, -1, 1_000_000_001):
        with pytest.raises(ValidationError):
            EntityId(bad)

    for bad_raw in ("", "0", "abc", "-5", "1" * 11):
        with pytest.raises(ValidationError):
            EntityId.parse(bad_raw)

    for bad_type in (True, "1", 1.5):
        with pytest.raises(TypeCheckError):
            EntityId(bad_type)  # type: ignore[arg-type]


def test_username_validation_and_immutability():
    u_min = Username("abc")
    u_max = Username("z" * 30)
    u = Username("mario_rossi.1-a")
    assert str(u) == "mario_rossi.1-a"
    assert u_min < u < u_max

    with pytest.raises(FrozenInstanceError):
        u.value = "other"  # type: ignore[misc]

    for bad in ("ab", "a" * 31, "mario rossi", "mario\n", "mario@"):
        with pytest.raises(ValidationError):
            Username(bad)

    with pytest.raises(TypeCheckError):
        Username(123)  # type: ignore[arg-type]


def test_email_validation():
    short_email = Email("a@b.it")
    assert str(short_email) == "a@b.it"

    long_local = "a" * 240
    long_email = Email(f"{long_local}@example.com")
    assert len(str(long_email)) == 252

    for bad in ("", "a@b", "not-an-email", "a@b.it\n", f"{'a' * 245}@example.com"):
        with pytest.raises(ValidationError):
            Email(bad)

    with pytest.raises(TypeCheckError):
        Email(None)  # type: ignore[arg-type]


def test_entity_name_validation():
    n_min = EntityName("Abc")
    n_max = EntityName("Z" * 50)
    n_valid = EntityName("Campo Nord - 1'A")
    assert str(n_valid) == "Campo Nord - 1'A"
    assert n_min < n_valid < n_max

    for bad in ("Ab", "A" * 51, "   ", "Campo<1>", "Città", "Campo\n"):
        with pytest.raises(ValidationError):
            EntityName(bad)

    with pytest.raises(TypeCheckError):
        EntityName(42)  # type: ignore[arg-type]


def test_password_read_once_masking_and_registration_rules():
    login_pwd = Password("short")
    assert login_pwd.is_consumed is False
    assert str(login_pwd) == "*****"
    assert repr(login_pwd) == "Password(*****)"
    assert "short" not in repr(login_pwd)
    assert login_pwd.consume() == "short"
    assert login_pwd.is_consumed is True

    with pytest.raises(ValidationError):
        login_pwd.consume()

    reg_pwd = Password.for_registration("Secur3Pass!")
    assert reg_pwd.consume() == "Secur3Pass!"

    for bad_reg in ("1234567", "a" * 129, "12345678"):
        with pytest.raises(ValidationError):
            Password.for_registration(bad_reg)

    for bad_any in ("", "a" * 129, "pass\nword", "pass\rword", "pass\x00word"):
        with pytest.raises(ValidationError):
            Password(bad_any)

    with pytest.raises(TypeCheckError):
        Password(12345678)

    sealed = Password("MySecret99!")
    for fn in (pickle.dumps, copy.copy, copy.deepcopy):
        with pytest.raises(TypeError):
            fn(sealed)


def test_auth_token_masking_header_and_transfer_block():
    tok = AuthToken("a1b2c3d4e5f6")
    assert str(tok) == "*****"
    assert repr(tok) == "AuthToken(*****)"
    assert "a1b2c3d4e5f6" not in repr(tok)
    assert tok.header_value() == "Token a1b2c3d4e5f6"

    for bad in ("short", "a" * 129, "bad token!", "tok\n123456"):
        with pytest.raises(ValidationError):
            AuthToken(bad)

    with pytest.raises(TypeCheckError):
        AuthToken(9999999999)

    for fn in (pickle.dumps, copy.copy, copy.deepcopy):
        with pytest.raises(TypeError):
            fn(tok)


def test_team_size_validation_and_properties():
    t5 = TeamSize(5)
    t7 = TeamSize.parse(" 7 ")
    assert t5.max_players == 10
    assert t5.label == "5 vs 5"
    assert str(t5) == "5 vs 5"
    assert t7.max_players == 14
    assert TeamSize(8).max_players == 16
    assert TeamSize(11).max_players == 22

    for bad in (4, 6, 0, 12):
        with pytest.raises(ValidationError):
            TeamSize(bad)

    for bad_raw in ("", "abc", "6"):
        with pytest.raises(ValidationError):
            TeamSize.parse(bad_raw)

    with pytest.raises(TypeCheckError):
        TeamSize(True)  # type: ignore[arg-type]


def test_price_per_player_private_constructor_and_bounds():
    with pytest.raises(ValidationError):
        PricePerPlayer(5)

    with pytest.raises(ValidationError):
        PricePerPlayer(5, create_key=object())

    p_min = PricePerPlayer.create(4)
    p_max = PricePerPlayer.create(10)
    p_parsed = PricePerPlayer.parse(" 6 ")
    assert p_min < p_parsed < p_max
    assert str(p_parsed) == "6 €"

    for bad_int in (3, 11):
        with pytest.raises(ValidationError):
            PricePerPlayer.create(bad_int)

    for bad_raw in ("", "5.5", "3", "11", "abc"):
        with pytest.raises(ValidationError):
            PricePerPlayer.parse(bad_raw)

    for bad_type in (True, 5.0, "5"):
        with pytest.raises(TypeCheckError):
            PricePerPlayer.create(bad_type)  # type: ignore[arg-type]


def test_match_slot_private_constructor_parse_iso_and_calendar():
    with pytest.raises(ValidationError):
        MatchSlot(date(2026, 12, 10), 18)

    with pytest.raises(TypeCheckError):
        MatchSlot.create(datetime(2026, 12, 10, 18, 0), 18)

    with pytest.raises(TypeCheckError):
        MatchSlot.create(date(2026, 12, 10), True)  # type: ignore[arg-type]

    slot_morning = MatchSlot.parse("2026-12-10 09:00")
    slot_night = MatchSlot.parse("2026-12-10 22")
    assert slot_morning < slot_night
    assert str(slot_morning) == "2026-12-10 09:00"
    assert slot_morning.to_api_iso() == "2026-12-10T09:00:00"

    slot_naive = MatchSlot.from_iso("2026-12-10T20:00:00")
    slot_utc = MatchSlot.from_iso("2026-12-10T19:00:00Z")
    assert slot_naive == slot_utc == MatchSlot.create(date(2026, 12, 10), 20)

    for bad_slot in (
        "2026-02-29 18:00",
        "2026-04-31 18:00",
        "2026-12-10 08:00",
        "2026-12-10 23:00",
        "2026-12-10 18:30",
        "bad-date-format",
    ):
        with pytest.raises(ValidationError):
            MatchSlot.parse(bad_slot)

    for bad_iso in (
        "not-an-iso-string",
        "2026-12-10T18:30:00",
        "2026-12-10T18:00:01",
        "2026-12-10T08:00:00",
    ):
        with pytest.raises(ValidationError):
            MatchSlot.from_iso(bad_iso)


def test_match_slot_booking_window_checks():
    ref_aware = datetime(2026, 12, 10, 15, 30, tzinfo=ROME_TZ)
    ref_naive = datetime(2026, 12, 10, 15, 30)

    valid_today = MatchSlot.create(date(2026, 12, 10), 16)
    valid_max_day = MatchSlot.create(date(2026, 12, 17), 22)
    assert valid_today.ensure_within_booking_window(ref_aware) == valid_today
    assert valid_today.ensure_within_booking_window(ref_naive) == valid_today
    assert valid_max_day.ensure_within_booking_window(ref_aware) == valid_max_day

    past_hour = MatchSlot.create(date(2026, 12, 10), 15)
    too_far = MatchSlot.create(date(2026, 12, 18), 10)
    with pytest.raises(ValidationError):
        past_hour.ensure_within_booking_window(ref_aware)
    with pytest.raises(ValidationError):
        too_far.ensure_within_booking_window(ref_aware)

    # Also cover default now=None and UTC-aware ref conversion
    tomorrow_rome = (datetime.now(ROME_TZ) + timedelta(days=1)).date()
    slot_tomorrow = MatchSlot.create(tomorrow_rome, 12)
    assert slot_tomorrow.ensure_within_booking_window() == slot_tomorrow
    assert valid_today.ensure_within_booking_window(
        datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc)
    ) == valid_today
