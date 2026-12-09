from datetime import datetime, timedelta
from unittest.mock import Mock

from tui.app import App
from tui.client import ApiClient, ApiError
from tui.domain import (
    ROME_TZ,
    AuthSession,
    AuthToken,
    Email,
    EntityId,
    EntityName,
    Match,
    MatchSlot,
    Pitch,
    PlayerProfile,
    PricePerPlayer,
    RegistrationInfo,
    TeamSize,
    UserInfo,
    Username,
)


def _future_slot_str(days_ahead: int = 1, hour: int = 20) -> str:
    day = (datetime.now(ROME_TZ) + timedelta(days=days_ahead)).date()
    return f"{day.isoformat()} {hour:02d}:00"


def _player_user(with_player: bool = True) -> UserInfo:
    player = (
        PlayerProfile(
            id=EntityId(7),
            username=Username("mario_rossi"),
            name=EntityName("Mario Rossi"),
            active=True,
        )
        if with_player
        else None
    )
    return UserInfo(
        id=EntityId(2),
        username=Username("mario_rossi"),
        email=Email("mario@example.com"),
        is_staff=False,
        player=player,
    )


def _pitch(pitch_id: int = 1, available: bool = True) -> Pitch:
    return Pitch(
        id=EntityId(pitch_id),
        name=EntityName("Campo Nord"),
        team_size=TeamSize(5),
        price_per_player=PricePerPlayer.create(6),
        available=available,
    )


def _match(match_id: int = 3, is_full: bool = False, with_reg: bool = True, org_id: int = 2) -> Match:
    regs = (
        (
            RegistrationInfo(
                id=EntityId(12),
                match_id=EntityId(match_id),
                player_id=EntityId(7),
                player_name=EntityName("Mario Rossi"),
            ),
        )
        if with_reg
        else ()
    )
    return Match(
        id=EntityId(match_id),
        pitch_id=EntityId(1),
        organizer_id=EntityId(org_id),
        organizer_username=Username("mario_rossi"),
        slot=MatchSlot.parse(_future_slot_str()),
        price_per_player=PricePerPlayer.create(6),
        is_full=is_full,
        registrations=regs,
    )


def test_player_cannot_see_staff_menu_and_can_browse_and_profile(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    user = _player_user()
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), user)
    client.list_pitches.side_effect = [(), (_pitch(1, True), _pitch(2, False)), (_pitch(1, True),)]
    client.list_matches.side_effect = [(), (_match(),)]
    client.get_me.return_value = user

    inputs = iter(
        [
            "1",
            "mario_rossi",
            "1",  # pitches empty
            "1",  # pitches populated
            "2",  # matches empty (uses pitches #2)
            "2",  # matches populated (uses empty? wait: list_pitches called twice above, let's keep enough!)
            "7",  # profile
            "0",  # logout
            "0",  # exit
        ]
    )
    client.list_pitches.side_effect = [
        (),
        (_pitch(1, True), _pitch(2, False)),
        (_pitch(1, True),),
        (_pitch(1, True),),
    ]
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Area Gestore" not in out
    assert "Nessun campo presente." in out
    assert "Campo Nord" in out
    assert "Nessuna partita trovata." in out
    assert "IN ATTESA" in out
    assert "Profilo giocatore #7: Mario Rossi (Attivo)" in out


def test_player_create_join_leave_and_cancel_match(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    user = _player_user()
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), user)
    created_match = _match(match_id=10, with_reg=False)
    client.list_pitches.return_value = (_pitch(1, True),)
    client.create_match.return_value = created_match
    client.join_match.side_effect = [
        RegistrationInfo(EntityId(20), EntityId(10), EntityId(7), EntityName("Mario Rossi")),
        ApiError("Auto-join failed.", status_code=400),
        RegistrationInfo(EntityId(21), EntityId(3), EntityId(7), EntityName("Mario Rossi")),
    ]
    client.list_matches.return_value = (_match(match_id=3, is_full=False, with_reg=True, org_id=2),)

    slot_str = _future_slot_str()
    inputs = iter(
        [
            "1",
            "mario_rossi",
            "3",  # create match + auto-join yes (after invalid retry)
            "99",  # invalid pitch id
            "1",
            "2026-02-29 20:00",  # invalid calendar retry
            slot_str,
            "maybe",  # invalid yes/no retry
            "s",
            "3",  # create match + auto-join fails gracefully
            "1",
            slot_str,
            "s",
            "3",  # create match without auto-join
            "1",
            slot_str,
            "n",
            "3",  # cancel create match at slot
            "1",
            "0",
            "3",  # cancel create match at pitch
            "0",
            "4",  # join match
            "3",
            "5",  # leave match
            "12",
            "6",  # cancel own match
            "3",
            "0",  # logout
            "0",  # exit
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Partita #10 creata" in out
    assert "Iscrizione alla partita completata." in out
    assert "Iscrizione #21 alla partita #3 confermata." in out
    assert "Iscrizione rimossa con successo." in out
    assert "Partita annullata con successo." in out
    client.leave_match.assert_called_once_with(EntityId(12))
    client.cancel_match.assert_called_once_with(EntityId(3))


def test_player_edge_cases_and_api_errors(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    user_no_player = _player_user(with_player=False)
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), user_no_player)
    client.list_pitches.side_effect = [
        (_pitch(1, available=False),),  # no available pitches
        ApiError("Server unavailable.", status_code=503),  # option 1 pitches error
        (_pitch(1, available=True),),  # option 2 matches -> list_pitches succeeds, list_matches raises 401
    ]
    client.list_matches.side_effect = [
        (_match(match_id=3, is_full=False, org_id=99),),  # no organized matches
        ApiError("Token expired.", status_code=401),
    ]
    client.get_me.side_effect = ApiError("Forbidden.", status_code=403)

    inputs = iter(
        [
            "1",
            "mario_rossi",
            "3",  # no available pitches
            "4",  # join without player profile
            "5",  # user has no player profile
            "6",  # no organized matches
            "1",  # pitches API error
            "2",  # matches API 401 -> prints Sessione scaduta
            "7",  # profile API error
            "0",  # logout
            "0",  # exit
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Nessun campo disponibile per nuove prenotazioni." in out
    assert "Serve un profilo giocatore attivo per unirsi a una partita." in out
    assert "Questo account non ha un profilo giocatore associato." in out
    assert "Non hai partite organizzate da te." in out
    assert "Errore: Server unavailable." in out
    assert "Sessione scaduta." in out
    assert "Errore: Forbidden." in out



def test_player_cancellations_not_registered_and_mutation_errors(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    user = _player_user(with_player=True)
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), user)
    client.list_pitches.return_value = (_pitch(1, True),)
    client.list_matches.side_effect = [
        (_match(match_id=3, is_full=True),),  # join: no waiting matches
        (_match(match_id=3, is_full=False, with_reg=False),),  # join: cancel with 0
        (_match(match_id=3, is_full=False, with_reg=False),),  # leave: no registrations for user
        (_match(match_id=3, is_full=False, with_reg=True),),  # leave: cancel with 0
        (_match(match_id=3, is_full=False, org_id=2),),  # cancel my match: cancel with 0
        ApiError("Read failed.", status_code=500),  # leave: ApiError
        ApiError("Read failed.", status_code=500),  # cancel_my_match: ApiError
    ]
    client.create_match.side_effect = ApiError("Slot busy.", status_code=400)

    slot_str = _future_slot_str()
    inputs = iter(
        [
            "1",
            "mario_rossi",
            "3",  # create_match ApiError
            "1",
            slot_str,
            "4",  # join: no waiting matches
            "4",  # join: cancel with 0
            "0",
            "5",  # leave: user has no registrations
            "5",  # leave: cancel with 0
            "0",
            "6",  # cancel own match: cancel with 0
            "0",
            "5",  # leave: list_matches ApiError
            "6",  # cancel_my_match: list_matches ApiError
            "0",  # logout
            "0",  # exit
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Errore: Slot busy." in out
    assert "Nessuna partita in attesa con posti disponibili." in out
    assert "Non risulti iscritto ad alcuna partita." in out
    assert "Errore: Read failed." in out
