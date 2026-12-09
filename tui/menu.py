from collections.abc import Callable
from dataclasses import InitVar, dataclass, field
from typing import Any, Optional

from valid8 import validate

from validation.dataclasses import validate_dataclass
from validation.regex import pattern


@dataclass(frozen=True, order=True)
class Key:
    value: str

    def __post_init__(self) -> None:
        validate_dataclass(self)
        validate("Key.value", self.value, min_len=1, max_len=10)
        validate("Key.value", self.value, custom=pattern(r"[0-9A-Za-z_-]+"))

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, order=True)
class Description:
    value: str

    def __post_init__(self) -> None:
        validate_dataclass(self)
        validate("Description.value", self.value, min_len=1, max_len=200)
        validate(
            "Description.value",
            self.value,
            custom=pattern(r"[0-9A-Za-zÀ-ÿ ':/().,;?!+\-_\[\]#€@]+"),
        )

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class Entry:
    key: Key
    description: Description
    on_selected: Callable[[], None] = field(default=lambda: None, compare=False)
    is_exit: bool = field(default=False)

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @staticmethod
    def create(
        key: str,
        description: str,
        on_selected: Optional[Callable[[], None]] = None,
        is_exit: bool = False,
    ) -> "Entry":
        if on_selected is None:
            return Entry(Key(key), Description(description), is_exit=is_exit)
        return Entry(Key(key), Description(description), on_selected, is_exit)


@dataclass(frozen=True)
class Menu:
    description: Description
    auto_select: Callable[[], None] = field(repr=False, compare=False)
    __entries: list[Entry] = field(default_factory=list, init=False, repr=False, compare=False)
    __key2entry: dict[Key, Entry] = field(default_factory=dict, init=False, repr=False, compare=False)
    create_key: InitVar[Any] = field(default=None)

    def __post_init__(self, create_key: Any) -> None:
        validate("create_key", create_key, custom=Menu.Builder.is_valid_key)
        validate_dataclass(self)

    def _add_entry(self, value: Entry, create_key: Any) -> None:
        validate("create_key", create_key, custom=Menu.Builder.is_valid_key)
        validate("value.key", value.key, custom=lambda k: k not in self.__key2entry)
        self.__entries.append(value)
        self.__key2entry[value.key] = value

    def _has_exit(self) -> bool:
        return any(entry.is_exit for entry in self.__entries)

    def __print(self) -> None:
        print(f"*** {self.description} ***")
        self.auto_select()
        for entry in self.__entries:
            print(f"{entry.key}:\t{entry.description}")

    def __select_from_input(self) -> bool:
        while True:
            line = input("? ")
            try:
                key = Key(line.strip())
                entry = self.__key2entry[key]
                entry.on_selected()
                return entry.is_exit
            except (KeyError, TypeError, ValueError):
                print("Invalid selection. Please, try again...")

    def run(self) -> None:
        while True:
            self.__print()
            if self.__select_from_input():
                return

    class Builder:
        __create_key = object()

        @staticmethod
        def is_valid_key(key: Any) -> bool:
            return key is Menu.Builder.__create_key

        def __init__(
            self,
            description: Description,
            auto_select: Callable[[], None] = lambda: None,
        ) -> None:
            self.__menu: Optional[Menu] = Menu(description, auto_select, Menu.Builder.__create_key)

        def with_entry(self, value: Entry) -> "Menu.Builder":
            validate("menu", self.__menu)
            self.__menu._add_entry(value, Menu.Builder.__create_key)  # type: ignore[union-attr]
            return self

        def build(self) -> "Menu":
            validate("menu", self.__menu)
            validate("menu.entries", self.__menu._has_exit(), equals=True)  # type: ignore[union-attr]
            res, self.__menu = self.__menu, None
            return res  # type: ignore[return-value]
