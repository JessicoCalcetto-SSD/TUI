from unittest.mock import Mock, patch

import tui.__main__ as tui_main
from tui.app import App
from tui.client import ApiClient, ApiError
from tui.domain import AuthSession, AuthToken, Email, EntityId, EntityName, PlayerProfile, UserInfo, Username


def _player_user() -> UserInfo:
    return UserInfo(
        id=EntityId(2),
        username=Username("mario_rossi"),
        email=Email("mario@example.com"),
        is_staff=False,
        player=PlayerProfile(
            id=EntityId(7),
            username=Username("mario_rossi"),
            name=EntityName("Mario Rossi"),
            active=True,
        ),
    )


def _session() -> AuthSession:
    return AuthSession(
        token=AuthToken("tok_1234567890abcdef"),
        user=_player_user(),
    )


def test_guest_exit(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    inputs = iter(["0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    App(client).run()
    out = capsys.readouterr().out
    assert "*** JessicoCalcetto - Accesso ***" in out
    assert "Arrivederci!" in out


def test_login_retry_cancel_error_and_logout(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    client.login.side_effect = [
        ApiError("Invalid credentials.", status_code=401),
        _session(),
    ]
    client.logout.side_effect = ApiError("Already invalid.", status_code=401)

    inputs = iter(
        [
            "1",
            "0",  # cancel login immediately
            "1",
            "bad user!",  # invalid username retry (must not echo!)
            "mario_rossi",
            "1",
            "mario_rossi",
            "0",  # logout from authenticated menu
            "0",  # exit guest menu
        ]
    )
    secrets = iter(["", "Secur3Pass!", "Secur3Pass!"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": next(secrets))

    App(client).run()
    out = capsys.readouterr().out

    assert "Input non valido. Riprova." in out
    assert "Password non valida. Riprova." in out
    assert "bad user!" not in out
    assert "Invalid credentials." in out
    assert "Sessione scaduta." in out
    assert "Accesso effettuato come mario_rossi." in out
    assert "Logout effettuato." in out


def test_register_flows_and_errors(monkeypatch, capsys):
    client = Mock(spec=ApiClient)
    client.register.side_effect = [
        ApiError("Username already exists.", status_code=400),
        _session(),
    ]

    inputs = iter(
        [
            "2",
            "0",  # cancel on username
            "2",
            "mario_rossi",
            "0",  # cancel on email
            "2",
            "mario_rossi",
            "mario@example.com",
            "bad<name>",  # invalid optional name retry
            "",  # skip optional name
            "2",
            "mario_rossi",
            "mario@example.com",
            "Mario Rossi",
            "0",  # logout
            "0",  # exit
        ]
    )
    secrets = iter(["12345678", "Secur3Pass!", "Secur3Pass!"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    monkeypatch.setattr("tui.app.getpass.getpass", lambda prompt="": next(secrets))

    App(client).run()
    out = capsys.readouterr().out

    assert "bad<name>" not in out
    assert "Errore: Username already exists." in out
    assert "Registrazione completata! Benvenuto mario_rossi." in out
    assert client.register.call_count == 2


def test_global_panic_boundary_hides_internal_traceback(monkeypatch, capsys):
    client = Mock(spec=ApiClient)

    def boom(prompt=""):
        raise RuntimeError("SECRET_INTERNAL_TRACEBACK_DATA")

    monkeypatch.setattr("builtins.input", boom)

    App(client).run()
    captured = capsys.readouterr()
    assert "Panic error!" in captured.err
    assert "SECRET_INTERNAL_TRACEBACK_DATA" not in captured.err
    assert "SECRET_INTERNAL_TRACEBACK_DATA" not in captured.out


def test_main_entrypoint():
    default_app = App()
    assert isinstance(default_app, App)

    with patch.object(App, "run") as mocked_run:
        tui_main.main("not_main")
        mocked_run.assert_not_called()
        tui_main.main("__main__")
        mocked_run.assert_called_once()
