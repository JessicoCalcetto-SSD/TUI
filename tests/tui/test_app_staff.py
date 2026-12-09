from datetime import datetime, timedelta
from unittest.mock import Mock

from tui.app import App
from tui.client import ApiClient, ApiError
from tui.domain import (
    ROME_TZ,
    AuthSession,
    AuthToken,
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


def _staff_user() -> UserInfo:
    return UserInfo(
        id=EntityId(1),
        username=Username("gestore_1"),
        email=None,
        is_staff=True,
        player=None,
    )


def _pitch(available: bool = True) -> Pitch:
    return Pitch(
        id=EntityId(1),
        name=EntityName("Campo Centrale"),
        team_size=TeamSize(5),
        price_per_player=PricePerPlayer.create(6),
        available=available,
    )


def _player(active: bool = True) -> PlayerProfile:
    return PlayerProfile(
        id=EntityId(7),
        username=Username("mario_rossi"),
        name=EntityName("Mario Rossi"),
        active=active,
    )


def _match() -> Match:
    day = (datetime.now(ROME_TZ) + timedelta(days=1)).date()
    return Match(
        id=EntityId(3),
        pitch_id=EntityId(1),
        organizer_id=EntityId(2),
        organizer_username=Username("mario_rossi"),
        slot=MatchSlot.create(day, 20),
        price_per_player=PricePerPlayer.create(6),
        is_full=False,
        registrations=(
            RegistrationInfo(
                id=EntityId(12),
                match_id=EntityId(3),
                player_id=EntityId(7),
                player_name=EntityName("Mario Rossi"),
            ),
        ),
    )


def test_staff_menu_all_operations_and_cancellations(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    staff = _staff_user()
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), staff)
    client.get_me.return_value = staff
    client.create_pitch.return_value = _pitch(True)
    client.list_pitches.return_value = (_pitch(True),)
    client.update_pitch.return_value = _pitch(False)
    client.list_players.return_value = (_player(True),)
    client.set_player_active.return_value = _player(False)
    client.list_matches.return_value = (_match(),)

    inputs = iter(
        [
            "1",
            "gestore_1",
            "7",  # profile as staff (email n/d, player assente)
            "8",  # enter Area Gestore
            "1",  # create pitch
            "Campo Centrale",
            "5",
            "6",
            "s",
            "2",  # toggle pitch
            "1",
            "3",  # delete pitch
            "1",
            "4",  # list players
            "5",  # toggle player
            "7",
            "6",  # delete player
            "7",
            "7",  # cancel any match
            "3",
            "8",  # remove any registration
            "12",
            "0",  # exit staff menu
            "0",  # logout
            "0",  # exit guest menu
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "*** Area Gestore (Admin) ***" in out
    assert "Campo #1 'Campo Centrale' creato con successo." in out
    assert "Campo #1 aggiornato: Non disponibile." in out
    assert "Campo eliminato con successo." in out
    assert "Giocatore #7 aggiornato: Disattivato." in out
    assert "Giocatore eliminato con successo." in out
    assert "Partita eliminata dal gestore." in out
    assert "Iscrizione rimossa dal gestore." in out
    assert "Email: n/d | Ruolo: Gestore" in out
    assert "Profilo giocatore: assente" in out


def test_staff_empty_lists_cancel_and_api_errors(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    staff = _staff_user()
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), staff)
    client.create_pitch.side_effect = ApiError("Pitch already exists.", status_code=400)
    client.list_pitches.side_effect = [
        (),  # toggle pitch empty
        (),  # delete pitch empty
        (_pitch(True),),  # cancel match empty
        (_pitch(True),),  # toggle pitch error
        (_pitch(True),),  # delete pitch error
        (_pitch(True),),  # cancel match error
    ]
    client.update_pitch.side_effect = ApiError("Cannot update pitch.", status_code=400)
    client.delete_pitch.side_effect = ApiError("Pitch has matches.", status_code=400)
    client.list_players.side_effect = [
        (),  # show players empty
        (),  # toggle player empty
        (),  # delete player empty
        (_player(False),),
        (_player(False),),
    ]
    client.set_player_active.side_effect = ApiError("Update failed.", status_code=400)
    client.delete_player.side_effect = ApiError("Player has registrations.", status_code=400)
    client.list_matches.side_effect = [
        (),  # cancel any match empty
        (),  # remove any registration empty
        (_match(),),
        (_match(),),
    ]
    client.cancel_match.side_effect = ApiError("Cancel failed.", status_code=400)
    client.leave_match.side_effect = ApiError("Remove failed.", status_code=400)

    inputs = iter(
        [
            "1",
            "gestore_1",
            "8",  # Area Gestore
            "1",  # create pitch error
            "Campo Centrale",
            "5",
            "6",
            "n",
            "1",  # create pitch cancelled at name
            "0",
            "2",  # toggle pitch empty
            "3",  # delete pitch empty
            "4",  # list players empty
            "5",  # toggle player empty
            "6",  # delete player empty
            "7",  # cancel match empty
            "8",  # remove reg empty
            "2",  # toggle pitch error
            "1",
            "3",  # delete pitch error
            "1",
            "5",  # toggle player error
            "7",
            "6",  # delete player error
            "7",
            "7",  # cancel match error
            "3",
            "8",  # remove reg error
            "12",
            "0",  # exit staff menu
            "0",  # logout
            "0",  # exit guest
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Errore: Pitch already exists." in out
    assert "Errore: Cannot update pitch." in out
    assert "Errore: Pitch has matches." in out
    assert "Errore: Update failed." in out
    assert "Errore: Player has registrations." in out
    assert "Errore: Cancel failed." in out
    assert "Errore: Remove failed." in out



def test_staff_cancellations_and_list_fetch_errors(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    staff = _staff_user()
    client.login.return_value = AuthSession(AuthToken("tok_1234567890abcdef"), staff)
    client.list_pitches.side_effect = [
        (_pitch(True),),  # toggle cancel with 0
        (_pitch(True),),  # delete cancel with 0
        (_pitch(True),),  # cancel any match cancel with 0
        ApiError("Pitches fetch error.", status_code=500),  # toggle fetch error
        ApiError("Pitches fetch error.", status_code=500),  # delete fetch error
        (_pitch(True),),  # cancel any match -> list_pitches succeeds, list_matches raises error
    ]
    client.list_players.side_effect = [
        (_player(True),),  # toggle cancel with 0
        (_player(True),),  # delete cancel with 0
        ApiError("Players fetch error.", status_code=500),  # show players error
        ApiError("Players fetch error.", status_code=500),  # toggle player error
        ApiError("Players fetch error.", status_code=500),  # delete player error
    ]
    client.list_matches.side_effect = [
        (_match(),),  # cancel match with 0
        (_match(),),  # remove reg with 0
        ApiError("Matches fetch error.", status_code=500),  # cancel match fetch error
        ApiError("Matches fetch error.", status_code=401),  # remove reg 401 resets user
    ]

    inputs = iter(
        [
            "1",
            "gestore_1",
            "8",  # Area Gestore
            "1",  # create pitch cancel at team_size
            "Campo Nord",
            "0",
            "1",  # create pitch cancel at price
            "Campo Nord",
            "5",
            "0",
            "2",  # toggle pitch cancel 0
            "0",
            "3",  # delete pitch cancel 0
            "0",
            "5",  # toggle player cancel 0
            "0",
            "6",  # delete player cancel 0
            "0",
            "7",  # cancel match cancel 0
            "0",
            "8",  # remove reg cancel 0
            "0",
            "2",  # toggle pitch fetch error
            "3",  # delete pitch fetch error
            "4",  # show players fetch error
            "5",  # toggle player fetch error
            "6",  # delete player fetch error
            "7",  # cancel match fetch error
            "8",  # remove reg 401 -> clears self.__user
            "0",  # exit staff menu
            "8",  # verify guard blocks re-entering staff menu after 401
            "0",  # logout
            "0",  # exit guest
        ]
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": "Secur3Pass!")

    App(client).run()
    out = capsys.readouterr().out

    assert "Errore: Pitches fetch error." in out
    assert "Errore: Players fetch error." in out
    assert "Errore: Matches fetch error." in out
    assert "Sessione non attiva" in out
