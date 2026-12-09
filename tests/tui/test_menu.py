from dataclasses import FrozenInstanceError
from unittest.mock import Mock

import pytest
from typeguard import TypeCheckError
from valid8 import ValidationError

from tui.menu import Description, Entry, Key, Menu


def test_key_valid_ordering_str_and_immutability():
    k1 = Key("1")
    k2 = Key("2")
    k_word = Key("login_1-a")
    assert str(k1) == "1"
    assert str(k_word) == "login_1-a"
    assert k1 < k2
    with pytest.raises(FrozenInstanceError):
        k1.value = "9"  # type: ignore[misc]


@pytest.mark.parametrize(
    "raw",
    ["", "a" * 11, "1\n2", "*", "<script>", "a b"],
)
def test_key_rejects_invalid_values(raw):
    with pytest.raises(ValidationError):
        Key(raw)


def test_key_rejects_wrong_type():
    with pytest.raises(TypeCheckError):
        Key(1)  # type: ignore[arg-type]


def test_description_valid_str_and_immutability():
    desc = Description("Prenotazioni: Campo 1 (50.00 €) - Città!")
    assert str(desc) == "Prenotazioni: Campo 1 (50.00 €) - Città!"
    assert Description("A") < Description("B")
    with pytest.raises(FrozenInstanceError):
        desc.value = "x"  # type: ignore[misc]


@pytest.mark.parametrize(
    "raw",
    ["", "a" * 201, "Line1\nLine2", "<script>alert(1)</script>", "$HOME"],
)
def test_description_rejects_invalid_values(raw):
    with pytest.raises(ValidationError):
        Description(raw)


def test_description_rejects_wrong_type():
    with pytest.raises(TypeCheckError):
        Description(None)  # type: ignore[arg-type]


def test_entry_creation_and_callbacks():
    mock_cb = Mock()
    e_default = Entry(Key("1"), Description("Default"))
    e_default.on_selected()
    assert e_default.is_exit is False

    e_created_default = Entry.create("0", "Exit", is_exit=True)
    e_created_default.on_selected()
    assert e_created_default.is_exit is True

    e_custom = Entry.create("2", "Run", on_selected=lambda: mock_cb())
    e_custom.on_selected()
    mock_cb.assert_called_once()

    with pytest.raises(TypeCheckError):
        Entry("1", Description("Bad"))  # type: ignore[arg-type]


def test_menu_cannot_be_instantiated_or_mutated_without_builder_key():
    with pytest.raises(ValidationError):
        Menu(Description("Main"), lambda: None)

    with pytest.raises(ValidationError):
        Menu(Description("Main"), lambda: None, create_key=object())

    menu = Menu.Builder(Description("Main")).with_entry(Entry.create("0", "Exit", is_exit=True)).build()
    with pytest.raises(ValidationError):
        menu._add_entry(Entry.create("1", "Hack"), object())


def test_menu_builder_enforces_exit_unique_keys_and_single_use():
    with pytest.raises(ValidationError):
        Menu.Builder(Description("Empty")).build()

    with pytest.raises(ValidationError):
        Menu.Builder(Description("No exit")).with_entry(Entry.create("1", "Action")).build()

    builder = Menu.Builder(Description("Dup")).with_entry(Entry.create("1", "First"))
    with pytest.raises(ValidationError):
        builder.with_entry(Entry.create("1", "Duplicate"))

    valid_builder = Menu.Builder(Description("Once")).with_entry(Entry.create("0", "Exit", is_exit=True))
    menu = valid_builder.build()
    assert isinstance(menu, Menu)

    with pytest.raises(ValidationError):
        valid_builder.build()

    with pytest.raises(ValidationError):
        valid_builder.with_entry(Entry.create("1", "After build"))


def test_menu_run_default_auto_select_and_selection_loop(monkeypatch, capsys):
    on_one = Mock()
    on_exit = Mock()
    menu = (
        Menu.Builder(Description("Menu Principale"))
        .with_entry(Entry.create("1", "Azione 1", on_selected=lambda: on_one()))
        .with_entry(Entry.create("0", "Esci", on_selected=lambda: on_exit(), is_exit=True))
        .build()
    )

    inputs = iter(["", "99", "<bad>", "  1  ", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    menu.run()
    out = capsys.readouterr().out

    on_one.assert_called_once()
    on_exit.assert_called_once()
    assert "*** Menu Principale ***" in out
    assert "1:\tAzione 1" in out
    assert "0:\tEsci" in out
    assert out.count("Invalid selection. Please, try again...") == 3
    assert "<bad>" not in out
    assert "99" not in out


def test_menu_run_custom_auto_select(monkeypatch, capsys):
    auto_select = Mock()
    menu = (
        Menu.Builder(Description("Con Header"), auto_select=lambda: auto_select())
        .with_entry(Entry.create("0", "Esci", is_exit=True))
        .build()
    )

    inputs = iter(["0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    menu.run()
    out = capsys.readouterr().out
    auto_select.assert_called_once()
    assert "*** Con Header ***" in out
