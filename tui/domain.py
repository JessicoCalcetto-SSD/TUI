import re
from dataclasses import InitVar, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

from typeguard import TypeCheckError, check_type
from valid8 import ValidationError, validate

from validation.dataclasses import validate_dataclass
from validation.regex import pattern

OPENING_HOUR = 9
CLOSING_LAST_SLOT_HOUR = 22
MAX_BOOKING_DAYS_AHEAD = 7
ROME_TZ = ZoneInfo("Europe/Rome")

_SLOT_INPUT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2})(?::00)?\Z")


def _reject_bool(value: Any) -> None:
    if isinstance(value, bool):
        raise TypeCheckError("Boolean value is not a valid integer.")


def _block_secret_transfer(*_args: Any, **_kwargs: Any) -> Any:
    raise TypeError("Sensitive objects cannot be copied or serialized.")


@dataclass(frozen=True, order=True)
class EntityId:
    value: int

    def __post_init__(self) -> None:
        _reject_bool(self.value)
        validate_dataclass(self)
        validate("EntityId.value", self.value, min_value=1, max_value=1_000_000_000)

    @staticmethod
    def parse(raw: str) -> "EntityId":
        cleaned = raw.strip()
        validate("EntityId", cleaned, min_len=1, max_len=10)
        validate("EntityId", cleaned, custom=pattern(r"[0-9]+"))
        return EntityId(int(cleaned))

    def __int__(self) -> int:
        return self.value

    def __str__(self) -> str:
        return str(self.value)


@dataclass(frozen=True, order=True)
class Username:
    value: str

    def __post_init__(self) -> None:
        validate_dataclass(self)
        validate("Username.value", self.value, min_len=3, max_len=30)
        validate("Username.value", self.value, custom=pattern(r"[A-Za-z0-9_.-]+"))

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, order=True)
class Email:
    value: str

    def __post_init__(self) -> None:
        validate_dataclass(self)
        validate("Email.value", self.value, min_len=3, max_len=254)
        validate(
            "Email.value",
            self.value,
            custom=pattern(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,63}"),
        )

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, order=True)
class EntityName:
    value: str

    def __post_init__(self) -> None:
        validate_dataclass(self)
        validate("EntityName.value", self.value, min_len=3, max_len=50)
        validate("EntityName.value", self.value, custom=lambda v: len(v.strip()) > 0)
        validate("EntityName.value", self.value, custom=pattern(r"[A-Za-z0-9 '\-]+"))

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, repr=False, eq=False)
class Password:
    """Read-Once sensitive credential: masked in repr/str, non-serializable, consumable once."""

    raw: InitVar[Any]
    _box: list[Optional[str]] = field(
        default_factory=lambda: [None],
        init=False,
        repr=False,
        compare=False,
    )

    def __post_init__(self, raw: Any) -> None:
        check_type(raw, str)
        validate("Password", raw, min_len=1, max_len=128)
        validate("Password", raw, custom=pattern(r"[^\r\n\x00]+"))
        self._box[0] = raw

    @staticmethod
    def for_registration(raw: str) -> "Password":
        validate("Password", raw, min_len=8, max_len=128)
        validate("Password", raw, custom=lambda s: not s.isdigit())
        return Password(raw)

    @property
    def is_consumed(self) -> bool:
        return self._box[0] is None

    def consume(self) -> str:
        secret = self._box[0]
        validate("Password", secret, instance_of=str, help_msg="Password has already been consumed.")
        self._box[0] = None
        return secret  # type: ignore[return-value]

    def __str__(self) -> str:
        return "*****"

    def __repr__(self) -> str:
        return "Password(*****)"

    __reduce__ = _block_secret_transfer
    __reduce_ex__ = _block_secret_transfer
    __copy__ = _block_secret_transfer
    __deepcopy__ = _block_secret_transfer


@dataclass(frozen=True, repr=False)
class AuthToken:
    """Masked, non-serializable authentication token."""

    raw: InitVar[Any]
    _value: str = field(init=False, repr=False)

    def __post_init__(self, raw: Any) -> None:
        check_type(raw, str)
        validate("AuthToken", raw, min_len=10, max_len=128)
        validate("AuthToken", raw, custom=pattern(r"[A-Za-z0-9_\-]+"))
        object.__setattr__(self, "_value", raw)

    def header_value(self) -> str:
        return f"Token {self._value}"

    def __str__(self) -> str:
        return "*****"

    def __repr__(self) -> str:
        return "AuthToken(*****)"

    __reduce__ = _block_secret_transfer
    __reduce_ex__ = _block_secret_transfer
    __copy__ = _block_secret_transfer
    __deepcopy__ = _block_secret_transfer


@dataclass(frozen=True, order=True)
class TeamSize:
    value: int

    def __post_init__(self) -> None:
        _reject_bool(self.value)
        validate_dataclass(self)
        validate("TeamSize.value", self.value, is_in={5, 7, 8, 11})

    @property
    def max_players(self) -> int:
        return self.value * 2

    @property
    def label(self) -> str:
        return f"{self.value} vs {self.value}"

    @staticmethod
    def parse(raw: str) -> "TeamSize":
        cleaned = raw.strip()
        validate("TeamSize", cleaned, min_len=1, max_len=2)
        validate("TeamSize", cleaned, custom=pattern(r"[0-9]+"))
        return TeamSize(int(cleaned))

    def __str__(self) -> str:
        return self.label


@dataclass(frozen=True, order=True)
class PricePerPlayer:
    euro: int
    create_key: InitVar[Any] = field(default=None)
    __create_key = object()

    def __post_init__(self, create_key: Any) -> None:
        validate("create_key", create_key, equals=self.__create_key)
        _reject_bool(self.euro)
        validate_dataclass(self)
        validate("PricePerPlayer.euro", self.euro, min_value=4, max_value=10)

    @staticmethod
    def create(euro: int) -> "PricePerPlayer":
        _reject_bool(euro)
        return PricePerPlayer(euro, PricePerPlayer.__create_key)

    @staticmethod
    def parse(raw: str) -> "PricePerPlayer":
        cleaned = raw.strip()
        validate("PricePerPlayer", cleaned, min_len=1, max_len=2)
        validate("PricePerPlayer", cleaned, custom=pattern(r"[0-9]+"))
        return PricePerPlayer.create(int(cleaned))

    def __str__(self) -> str:
        return f"{self.euro} €"


@dataclass(frozen=True, order=True)
class MatchSlot:
    day: date
    hour: int
    create_key: InitVar[Any] = field(default=None)
    __create_key = object()

    def __post_init__(self, create_key: Any) -> None:
        validate("create_key", create_key, equals=self.__create_key)
        if isinstance(self.day, datetime):
            raise TypeCheckError("MatchSlot.day must be a date, not datetime.")
        _reject_bool(self.hour)
        validate_dataclass(self)
        validate(
            "MatchSlot.hour",
            self.hour,
            min_value=OPENING_HOUR,
            max_value=CLOSING_LAST_SLOT_HOUR,
        )

    @staticmethod
    def create(day: date, hour: int) -> "MatchSlot":
        return MatchSlot(day, hour, MatchSlot.__create_key)

    @staticmethod
    def parse(raw: str) -> "MatchSlot":
        cleaned = raw.strip()
        validate("MatchSlot", cleaned, min_len=12, max_len=16)
        match = _SLOT_INPUT_RE.fullmatch(cleaned)
        validate("MatchSlot", match, help_msg="Invalid slot format (expected YYYY-MM-DD HH:00).")
        year, month, day_num, hour_num = (int(part) for part in match.groups())  # type: ignore[union-attr]
        parsed_day: Optional[date] = None
        try:
            parsed_day = date(year, month, day_num)
        except ValueError:
            pass
        validate("MatchSlot.date", parsed_day, help_msg="Invalid calendar date.")
        return MatchSlot.create(parsed_day, hour_num)  # type: ignore[arg-type]

    @staticmethod
    def from_iso(raw: str) -> "MatchSlot":
        cleaned = raw.strip()
        validate("MatchSlot", cleaned, min_len=16, max_len=35)
        dt: Optional[datetime] = None
        try:
            dt = datetime.fromisoformat(cleaned)
        except ValueError:
            pass
        validate("MatchSlot", dt, help_msg="Invalid ISO datetime.")
        if dt.tzinfo is not None:  # type: ignore[union-attr]
            dt = dt.astimezone(ROME_TZ)  # type: ignore[union-attr]
        validate("MatchSlot.minute", dt.minute, equals=0)  # type: ignore[union-attr]
        validate("MatchSlot.second", dt.second, equals=0)  # type: ignore[union-attr]
        validate("MatchSlot.microsecond", dt.microsecond, equals=0)  # type: ignore[union-attr]
        return MatchSlot.create(dt.date(), dt.hour)  # type: ignore[union-attr]

    def ensure_within_booking_window(self, now: Optional[datetime] = None) -> "MatchSlot":
        if now is None:
            ref = datetime.now(ROME_TZ)
        elif now.tzinfo is None:
            ref = now.replace(tzinfo=ROME_TZ)
        else:
            ref = now.astimezone(ROME_TZ)

        slot_dt = datetime(
            self.day.year,
            self.day.month,
            self.day.day,
            self.hour,
            0,
            0,
            tzinfo=ROME_TZ,
        )
        validate("MatchSlot", slot_dt > ref, equals=True)
        max_day = ref.date() + timedelta(days=MAX_BOOKING_DAYS_AHEAD)
        validate("MatchSlot.day", self.day <= max_day, equals=True)
        return self

    def to_api_iso(self) -> str:
        return f"{self.day.isoformat()}T{self.hour:02d}:00:00"

    def __str__(self) -> str:
        return f"{self.day.isoformat()} {self.hour:02d}:00"



def _require_mapping(data: Any, entity: str) -> dict[str, Any]:
    validate(entity, data, instance_of=dict)
    return data


def _require_key(data: dict[str, Any], key: str, entity: str) -> Any:
    validate(f"{entity}.{key}", key in data, equals=True)
    return data[key]


def _require_bool(value: Any, name: str) -> bool:
    validate(name, value, instance_of=bool)
    return value


@dataclass(frozen=True)
class Pitch:
    id: EntityId
    name: EntityName
    team_size: TeamSize
    price_per_player: PricePerPlayer
    available: bool

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @property
    def max_players(self) -> int:
        return self.team_size.max_players

    @staticmethod
    def from_api(data: Any) -> "Pitch":
        mapping = _require_mapping(data, "Pitch")
        team_size = TeamSize(_require_key(mapping, "team_size", "Pitch"))
        if "max_players" in mapping:
            validate("Pitch.max_players", mapping["max_players"], equals=team_size.max_players)
        return Pitch(
            id=EntityId(_require_key(mapping, "id", "Pitch")),
            name=EntityName(_require_key(mapping, "name", "Pitch")),
            team_size=team_size,
            price_per_player=PricePerPlayer.create(_require_key(mapping, "price_per_player", "Pitch")),
            available=_require_bool(_require_key(mapping, "available", "Pitch"), "Pitch.available"),
        )


@dataclass(frozen=True)
class PlayerProfile:
    id: EntityId
    username: Username
    name: EntityName
    active: bool

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @staticmethod
    def from_api(data: Any) -> "PlayerProfile":
        mapping = _require_mapping(data, "PlayerProfile")
        return PlayerProfile(
            id=EntityId(_require_key(mapping, "id", "PlayerProfile")),
            username=Username(_require_key(mapping, "username", "PlayerProfile")),
            name=EntityName(_require_key(mapping, "name", "PlayerProfile")),
            active=_require_bool(_require_key(mapping, "active", "PlayerProfile"), "PlayerProfile.active"),
        )


@dataclass(frozen=True)
class UserInfo:
    id: EntityId
    username: Username
    email: Optional[Email]
    is_staff: bool
    player: Optional[PlayerProfile] = None

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @staticmethod
    def from_api(data: Any) -> "UserInfo":
        mapping = _require_mapping(data, "UserInfo")
        raw_email = mapping.get("email")
        email = Email(raw_email) if isinstance(raw_email, str) and raw_email != "" else None
        raw_player = mapping.get("player")
        player = PlayerProfile.from_api(raw_player) if raw_player is not None else None
        return UserInfo(
            id=EntityId(_require_key(mapping, "id", "UserInfo")),
            username=Username(_require_key(mapping, "username", "UserInfo")),
            email=email,
            is_staff=_require_bool(_require_key(mapping, "is_staff", "UserInfo"), "UserInfo.is_staff"),
            player=player,
        )


@dataclass(frozen=True)
class RegistrationInfo:
    id: EntityId
    match_id: EntityId
    player_id: EntityId
    player_name: EntityName

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @staticmethod
    def from_api(data: Any) -> "RegistrationInfo":
        mapping = _require_mapping(data, "RegistrationInfo")
        return RegistrationInfo(
            id=EntityId(_require_key(mapping, "id", "RegistrationInfo")),
            match_id=EntityId(_require_key(mapping, "match", "RegistrationInfo")),
            player_id=EntityId(_require_key(mapping, "player", "RegistrationInfo")),
            player_name=EntityName(_require_key(mapping, "player_name", "RegistrationInfo")),
        )


@dataclass(frozen=True)
class Match:
    id: EntityId
    pitch_id: EntityId
    organizer_id: EntityId
    organizer_username: Username
    slot: MatchSlot
    price_per_player: PricePerPlayer
    is_full: bool
    registrations: tuple[RegistrationInfo, ...] = ()

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @property
    def status_label(self) -> str:
        return "CONFERMATO" if self.is_full else "IN ATTESA"

    @property
    def registered_count(self) -> int:
        return len(self.registrations)

    @staticmethod
    def from_api(data: Any) -> "Match":
        mapping = _require_mapping(data, "Match")
        raw_regs = _require_key(mapping, "registrations", "Match")
        validate("Match.registrations", raw_regs, instance_of=list)
        regs = tuple(RegistrationInfo.from_api(item) for item in raw_regs)
        return Match(
            id=EntityId(_require_key(mapping, "id", "Match")),
            pitch_id=EntityId(_require_key(mapping, "pitch", "Match")),
            organizer_id=EntityId(_require_key(mapping, "organizer", "Match")),
            organizer_username=Username(_require_key(mapping, "organizer_username", "Match")),
            slot=MatchSlot.from_iso(_require_key(mapping, "scheduled_at", "Match")),
            price_per_player=PricePerPlayer.create(_require_key(mapping, "price_per_player", "Match")),
            is_full=_require_bool(_require_key(mapping, "is_full", "Match"), "Match.is_full"),
            registrations=regs,
        )


@dataclass(frozen=True)
class AuthSession:
    token: AuthToken
    user: UserInfo

    def __post_init__(self) -> None:
        validate_dataclass(self)

    @staticmethod
    def from_api(data: Any) -> "AuthSession":
        mapping = _require_mapping(data, "AuthSession")
        return AuthSession(
            token=AuthToken(_require_key(mapping, "token", "AuthSession")),
            user=UserInfo.from_api(_require_key(mapping, "user", "AuthSession")),
        )
