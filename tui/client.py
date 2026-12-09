from collections.abc import Callable
from typing import Any, Optional

import requests
from typeguard import TypeCheckError
from valid8 import ValidationError, validate

from tui.domain import (
    AuthSession,
    AuthToken,
    Email,
    EntityId,
    EntityName,
    Match,
    MatchSlot,
    Password,
    Pitch,
    PlayerProfile,
    PricePerPlayer,
    RegistrationInfo,
    TeamSize,
    UserInfo,
    Username,
    _reject_bool,
)
from validation.regex import pattern


class ApiError(Exception):
    """Domain-safe API error carrying clean messages without stack traces or raw secrets."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _extract_error_message(payload: Any, status_code: int) -> str:
    if status_code >= 500:
        return "Internal server error. Please try again later."
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()
        non_field = payload.get("non_field_errors")
        if isinstance(non_field, list) and non_field:
            return " ".join(str(item) for item in non_field)
        parts: list[str] = []
        for field_name, messages in payload.items():
            if isinstance(messages, list):
                parts.append(f"{field_name}: {' '.join(str(item) for item in messages)}")
            elif isinstance(messages, str):
                parts.append(f"{field_name}: {messages}")
        if parts:
            return " | ".join(parts)
    if isinstance(payload, list) and payload:
        return " ".join(str(item) for item in payload)
    return f"Request failed (HTTP {status_code})."


class ApiClient:
    """HTTP client communicating with the JessicoCalcetto DRF backend."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000/api",
        timeout: float = 8.0,
        session: Optional[requests.Session] = None,
    ) -> None:
        cleaned_url = base_url.strip().rstrip("/")
        validate("base_url", cleaned_url, min_len=10, max_len=200)
        validate("base_url", cleaned_url, custom=pattern(r"https?://[^\s]+"))
        _reject_bool(timeout)
        validate("timeout", timeout, min_value=0.5, max_value=60.0)

        self.__base_url = cleaned_url
        self.__timeout = float(timeout)
        self.__session = session if session is not None else requests.Session()
        self.__token: Optional[AuthToken] = None

    @property
    def base_url(self) -> str:
        return self.__base_url

    @property
    def has_token(self) -> bool:
        return self.__token is not None

    def set_token(self, token: Optional[AuthToken]) -> None:
        self.__token = token

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: Optional[dict[str, Any]] = None,
        auth: bool = True,
    ) -> Any:
        headers: dict[str, str] = {"Accept": "application/json"}
        if auth and self.__token is not None:
            headers["Authorization"] = self.__token.header_value()

        try:
            response = self.__session.request(
                method=method,
                url=f"{self.__base_url}{path}",
                json=payload,
                headers=headers,
                timeout=self.__timeout,
            )
        except requests.Timeout as exc:
            raise ApiError("Request timed out. Please try again later.") from exc
        except requests.RequestException as exc:
            raise ApiError("Unable to reach the backend server.") from exc

        if response.status_code == 204:
            return None

        try:
            data = response.json()
        except ValueError:
            data = None

        if response.status_code == 401 and auth:
            self.__token = None

        if not (200 <= response.status_code < 300):
            raise ApiError(
                _extract_error_message(data, response.status_code),
                status_code=response.status_code,
            )

        return data

    def _parse(self, parser: Callable[[Any], Any], data: Any) -> Any:
        try:
            return parser(data)
        except (ValidationError, TypeCheckError, TypeError, ValueError) as exc:
            raise ApiError("Invalid data received from server.") from exc

    def _parse_list(self, parser: Callable[[Any], Any], data: Any) -> tuple[Any, ...]:
        if not isinstance(data, list):
            raise ApiError("Invalid data received from server.")
        return tuple(self._parse(parser, item) for item in data)

    def register(
        self,
        username: Username,
        email: Email,
        password: Password,
        name: Optional[EntityName] = None,
    ) -> AuthSession:
        body: dict[str, Any] = {
            "username": str(username),
            "email": str(email),
            "password": password.consume(),
        }
        if name is not None:
            body["name"] = str(name)
        data = self._request("POST", "/auth/register/", payload=body, auth=False)
        session: AuthSession = self._parse(AuthSession.from_api, data)
        self.__token = session.token
        return session

    def login(self, username: Username, password: Password) -> AuthSession:
        body = {
            "username": str(username),
            "password": password.consume(),
        }
        data = self._request("POST", "/auth/login/", payload=body, auth=False)
        session: AuthSession = self._parse(AuthSession.from_api, data)
        self.__token = session.token
        return session

    def logout(self) -> None:
        try:
            if self.__token is not None:
                self._request("POST", "/auth/logout/", auth=True)
        finally:
            self.__token = None

    def get_me(self) -> UserInfo:
        data = self._request("GET", "/auth/me/", auth=True)
        return self._parse(UserInfo.from_api, data)

    def list_pitches(self) -> tuple[Pitch, ...]:
        data = self._request("GET", "/pitches/", auth=True)
        return self._parse_list(Pitch.from_api, data)

    def create_pitch(
        self,
        name: EntityName,
        team_size: TeamSize,
        price_per_player: PricePerPlayer,
        available: bool = True,
    ) -> Pitch:
        payload = {
            "name": str(name),
            "team_size": team_size.value,
            "price_per_player": price_per_player.euro,
            "available": available,
        }
        data = self._request("POST", "/pitches/", payload=payload, auth=True)
        return self._parse(Pitch.from_api, data)

    def update_pitch(
        self,
        pitch_id: EntityId,
        *,
        name: Optional[EntityName] = None,
        team_size: Optional[TeamSize] = None,
        price_per_player: Optional[PricePerPlayer] = None,
        available: Optional[bool] = None,
    ) -> Pitch:
        payload: dict[str, Any] = {}
        if name is not None:
            payload["name"] = str(name)
        if team_size is not None:
            payload["team_size"] = team_size.value
        if price_per_player is not None:
            payload["price_per_player"] = price_per_player.euro
        if available is not None:
            payload["available"] = available
        validate("update_pitch.payload", len(payload) > 0, equals=True)
        data = self._request("PATCH", f"/pitches/{int(pitch_id)}/", payload=payload, auth=True)
        return self._parse(Pitch.from_api, data)

    def delete_pitch(self, pitch_id: EntityId) -> None:
        self._request("DELETE", f"/pitches/{int(pitch_id)}/", auth=True)

    def list_players(self) -> tuple[PlayerProfile, ...]:
        data = self._request("GET", "/players/", auth=True)
        return self._parse_list(PlayerProfile.from_api, data)

    def set_player_active(self, player_id: EntityId, active: bool) -> PlayerProfile:
        data = self._request(
            "PATCH",
            f"/players/{int(player_id)}/",
            payload={"active": active},
            auth=True,
        )
        return self._parse(PlayerProfile.from_api, data)

    def delete_player(self, player_id: EntityId) -> None:
        self._request("DELETE", f"/players/{int(player_id)}/", auth=True)

    def list_matches(self) -> tuple[Match, ...]:
        data = self._request("GET", "/matches/", auth=True)
        return self._parse_list(Match.from_api, data)

    def create_match(self, pitch_id: EntityId, slot: MatchSlot) -> Match:
        payload = {
            "pitch": int(pitch_id),
            "scheduled_at": slot.to_api_iso(),
        }
        data = self._request("POST", "/matches/", payload=payload, auth=True)
        return self._parse(Match.from_api, data)

    def cancel_match(self, match_id: EntityId) -> None:
        self._request("DELETE", f"/matches/{int(match_id)}/", auth=True)

    def join_match(self, match_id: EntityId) -> RegistrationInfo:
        data = self._request(
            "POST",
            "/registrations/",
            payload={"match": int(match_id)},
            auth=True,
        )
        return self._parse(RegistrationInfo.from_api, data)

    def leave_match(self, registration_id: EntityId) -> None:
        self._request("DELETE", f"/registrations/{int(registration_id)}/", auth=True)
