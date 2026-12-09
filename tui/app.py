import getpass
import sys
from collections.abc import Callable
from typing import Any, Optional

from typeguard import TypeCheckError
from valid8 import ValidationError

from tui.client import ApiClient, ApiError
from tui.domain import (
    Email,
    EntityId,
    EntityName,
    Match,
    MatchSlot,
    Password,
    Pitch,
    PricePerPlayer,
    TeamSize,
    UserInfo,
    Username,
)
from tui.menu import Description, Entry, Menu


class App:
    """Interactive terminal application for JessicoCalcetto."""

    def __init__(self, client: Optional[ApiClient] = None) -> None:
        self.__client: ApiClient = client if client is not None else ApiClient()
        self.__user: Optional[UserInfo] = None

    @staticmethod
    def __read(prompt: str, builder: Callable[[str], Any], allow_cancel: bool = True) -> Any:
        while True:
            line = input(f"{prompt}: ").strip()
            if allow_cancel and line == "0":
                return None
            try:
                return builder(line)
            except (TypeError, ValueError, ValidationError, TypeCheckError):
                print("Input non valido. Riprova.")

    @staticmethod
    def __read_optional(prompt: str, builder: Callable[[str], Any]) -> Any:
        while True:
            line = input(f"{prompt} (Invio per saltare): ").strip()
            if line == "":
                return None
            try:
                return builder(line)
            except (TypeError, ValueError, ValidationError, TypeCheckError):
                print("Input non valido. Riprova.")

    @staticmethod
    def __read_secret(prompt: str, builder: Callable[[str], Password]) -> Password:
        while True:
            raw = getpass.getpass(f"{prompt}: ")
            try:
                return builder(raw)
            except (TypeError, ValueError, ValidationError, TypeCheckError):
                print("Password non valida. Riprova.")

    @staticmethod
    def __read_yes_no(prompt: str) -> bool:
        while True:
            line = input(f"{prompt} (s/n): ").strip().lower()
            if line in {"s", "si"}:
                return True
            if line in {"n", "no"}:
                return False
            print("Rispondi 's' oppure 'n'.")

    def __handle_api_error(self, err: ApiError) -> None:
        print(f"Errore: {err.message}")
        if err.status_code == 401:
            self.__user = None
            print("Sessione scaduta. Effettua nuovamente il login.")

    def __call_api(self, action: Callable[[], Any]) -> tuple[bool, Any]:
        try:
            return True, action()
        except ApiError as err:
            self.__handle_api_error(err)
            return False, None

    def run(self) -> None:
        """Top-level entry point with global panic boundary (never exposes tracebacks)."""
        try:
            self.__run()
        except Exception:
            print("Panic error!", file=sys.stderr)

    def __run(self) -> None:
        guest_menu = (
            Menu.Builder(Description("JessicoCalcetto - Accesso"))
            .with_entry(Entry.create("1", "Accedi", on_selected=self.__login))
            .with_entry(Entry.create("2", "Registrati", on_selected=self.__register))
            .with_entry(
                Entry.create(
                    "0",
                    "Esci",
                    on_selected=lambda: print("Arrivederci!"),
                    is_exit=True,
                )
            )
            .build()
        )
        guest_menu.run()

    def __login(self) -> None:
        username = self.__read("Username (0 per annullare)", Username)
        if username is None:
            return
        password = self.__read_secret("Password", Password)
        ok, session = self.__call_api(lambda: self.__client.login(username, password))
        if not ok:
            return
        self.__user = session.user
        print(f"Accesso effettuato come {self.__user.username}.")
        self.__run_authenticated_menu()

    def __register(self) -> None:
        username = self.__read("Username (3-30 caratteri, 0 per annullare)", Username)
        if username is None:
            return
        email = self.__read("Email (0 per annullare)", Email)
        if email is None:
            return
        name = self.__read_optional("Nome visibile", EntityName)
        password = self.__read_secret(
            "Password (min 8 caratteri, non solo cifre)",
            Password.for_registration,
        )
        ok, session = self.__call_api(
            lambda: self.__client.register(username, email, password, name=name)
        )
        if not ok:
            return
        self.__user = session.user
        print(f"Registrazione completata! Benvenuto {self.__user.username}.")
        self.__run_authenticated_menu()

    def __logout(self) -> None:
        try:
            self.__client.logout()
        except ApiError:
            pass
        self.__user = None
        print("Logout effettuato.")

    def __print_session_header(self) -> None:
        if self.__user is None:
            print("Sessione non attiva (usa 0 per tornare al menu di accesso).")
            return
        role = "Gestore" if self.__user.is_staff else "Giocatore"
        print(f"Utente: {self.__user.username} ({role})")

    def __run_authenticated_menu(self) -> None:
        builder = (
            Menu.Builder(
                Description("JessicoCalcetto - Menu Principale"),
                auto_select=self.__print_session_header,
            )
            .with_entry(Entry.create("1", "Visualizza campi", on_selected=self.__show_pitches))
            .with_entry(Entry.create("2", "Visualizza partite", on_selected=self.__show_matches))
            .with_entry(Entry.create("3", "Crea nuova partita", on_selected=self.__create_match))
            .with_entry(Entry.create("4", "Unisciti a una partita", on_selected=self.__join_match))
            .with_entry(Entry.create("5", "Lascia una partita", on_selected=self.__leave_match))
            .with_entry(Entry.create("6", "Annulla una mia partita", on_selected=self.__cancel_my_match))
            .with_entry(Entry.create("7", "Il mio profilo", on_selected=self.__show_profile))
        )
        if self.__user is not None and self.__user.is_staff:
            builder.with_entry(
                Entry.create("8", "Area Gestore (Admin)", on_selected=self.__run_staff_menu)
            )
        menu = builder.with_entry(
            Entry.create("0", "Logout", on_selected=self.__logout, is_exit=True)
        ).build()
        menu.run()

    @staticmethod
    def __print_pitches(pitches: tuple[Pitch, ...]) -> None:
        if not pitches:
            print("Nessun campo presente.")
            return
        print("ID | Nome | Formato | Max giocatori | Prezzo | Stato")
        for pitch in pitches:
            status = "Disponibile" if pitch.available else "Non disponibile"
            print(
                f"{pitch.id} | {pitch.name} | {pitch.team_size} | "
                f"{pitch.max_players} | {pitch.price_per_player} | {status}"
            )

    @staticmethod
    def __print_matches(
        matches: tuple[Match, ...],
        pitch_by_id: dict[EntityId, Pitch],
    ) -> None:
        if not matches:
            print("Nessuna partita trovata.")
            return
        for match in matches:
            pitch = pitch_by_id.get(match.pitch_id)
            pitch_label = str(pitch.name) if pitch is not None else f"Campo #{match.pitch_id}"
            max_players = str(pitch.max_players) if pitch is not None else "?"
            players_list = ", ".join(str(reg.player_name) for reg in match.registrations) or "nessuno"
            print(
                f"Match #{match.id} | {pitch_label} | {match.slot} | {match.status_label} | "
                f"{match.registered_count}/{max_players} | {match.price_per_player} | "
                f"Org: {match.organizer_username} | Iscritti: {players_list}"
            )

    @staticmethod
    def __parse_id_in_set(raw: str, allowed_ids: set[EntityId]) -> EntityId:
        entity_id = EntityId.parse(raw)
        if entity_id not in allowed_ids:
            raise ValueError("Selected ID is not in allowed options.")
        return entity_id

    def __show_pitches(self) -> None:
        ok, pitches = self.__call_api(self.__client.list_pitches)
        if ok:
            self.__print_pitches(pitches)

    def __show_matches(self) -> None:
        ok, data = self.__call_api(
            lambda: (self.__client.list_pitches(), self.__client.list_matches())
        )
        if not ok:
            return
        pitches, matches = data
        self.__print_matches(matches, {pitch.id: pitch for pitch in pitches})

    def __create_match(self) -> None:
        ok, pitches = self.__call_api(self.__client.list_pitches)
        if not ok:
            return

        available_pitches = tuple(pitch for pitch in pitches if pitch.available)
        if not available_pitches:
            print("Nessun campo disponibile per nuove prenotazioni.")
            return

        self.__print_pitches(available_pitches)
        pitch_id = self.__read(
            "ID campo (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {p.id for p in available_pitches}),
        )
        if pitch_id is None:
            return

        slot = self.__read(
            "Data e ora YYYY-MM-DD HH:00 (09:00-22:00, max 7gg, 0 per annullare)",
            lambda raw: MatchSlot.parse(raw).ensure_within_booking_window(),
        )
        if slot is None:
            return

        ok, created = self.__call_api(lambda: self.__client.create_match(pitch_id, slot))
        if not ok:
            return

        print(f"Partita #{created.id} creata ({created.status_label}) per {created.slot}.")
        if self.__user is not None and self.__user.player is not None and self.__user.player.active:
            if self.__read_yes_no("Vuoi iscriverti subito come primo giocatore?"):
                joined_ok, _ = self.__call_api(lambda: self.__client.join_match(created.id))
                if joined_ok:
                    print("Iscrizione alla partita completata.")

    def __join_match(self) -> None:
        if self.__user is None or self.__user.player is None or not self.__user.player.active:
            print("Serve un profilo giocatore attivo per unirsi a una partita.")
            return

        ok, data = self.__call_api(
            lambda: (self.__client.list_pitches(), self.__client.list_matches())
        )
        if not ok:
            return
        pitches, matches = data

        waiting_matches = tuple(match for match in matches if not match.is_full)
        if not waiting_matches:
            print("Nessuna partita in attesa con posti disponibili.")
            return

        self.__print_matches(waiting_matches, {pitch.id: pitch for pitch in pitches})
        match_id = self.__read(
            "ID partita a cui unirti (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {m.id for m in waiting_matches}),
        )
        if match_id is None:
            return

        ok, reg = self.__call_api(lambda: self.__client.join_match(match_id))
        if ok:
            print(f"Iscrizione #{reg.id} alla partita #{reg.match_id} confermata.")

    def __leave_match(self) -> None:
        if self.__user is None or self.__user.player is None:
            print("Questo account non ha un profilo giocatore associato.")
            return

        ok, matches = self.__call_api(self.__client.list_matches)
        if not ok:
            return

        my_player_id = self.__user.player.id
        my_regs = [
            (reg.id, match)
            for match in matches
            for reg in match.registrations
            if reg.player_id == my_player_id
        ]
        if not my_regs:
            print("Non risulti iscritto ad alcuna partita.")
            return

        for reg_id, match in my_regs:
            print(f"Iscrizione #{reg_id} -> Partita #{match.id} ({match.slot}, {match.status_label})")

        chosen_id = self.__read(
            "ID iscrizione da annullare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {reg_id for reg_id, _ in my_regs}),
        )
        if chosen_id is None:
            return

        ok, _ = self.__call_api(lambda: self.__client.leave_match(chosen_id))
        if ok:
            print("Iscrizione rimossa con successo.")

    def __cancel_my_match(self) -> None:
        if self.__user is None:
            return
        ok, matches = self.__call_api(self.__client.list_matches)
        if not ok:
            return

        my_matches = tuple(match for match in matches if match.organizer_id == self.__user.id)
        if not my_matches:
            print("Non hai partite organizzate da te.")
            return

        for match in my_matches:
            print(f"Partita #{match.id} | {match.slot} | {match.status_label}")

        match_id = self.__read(
            "ID partita da annullare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {m.id for m in my_matches}),
        )
        if match_id is None:
            return

        ok, _ = self.__call_api(lambda: self.__client.cancel_match(match_id))
        if ok:
            print("Partita annullata con successo.")

    def __show_profile(self) -> None:
        ok, user = self.__call_api(self.__client.get_me)
        if not ok:
            return

        self.__user = user
        role = "Gestore" if user.is_staff else "Giocatore"
        email_str = str(user.email) if user.email is not None else "n/d"
        print(f"Username: {user.username} | Email: {email_str} | Ruolo: {role}")
        if user.player is not None:
            player_state = "Attivo" if user.player.active else "Disattivato"
            print(f"Profilo giocatore #{user.player.id}: {user.player.name} ({player_state})")
        else:
            print("Profilo giocatore: assente")

    def __run_staff_menu(self) -> None:
        if self.__user is None or not self.__user.is_staff:
            return
        staff_menu = (
            Menu.Builder(Description("Area Gestore (Admin)"))
            .with_entry(Entry.create("1", "Crea nuovo campo", on_selected=self.__staff_create_pitch))
            .with_entry(Entry.create("2", "Attiva/Disattiva campo", on_selected=self.__staff_toggle_pitch))
            .with_entry(Entry.create("3", "Elimina campo", on_selected=self.__staff_delete_pitch))
            .with_entry(Entry.create("4", "Lista giocatori", on_selected=self.__staff_show_players))
            .with_entry(Entry.create("5", "Attiva/Disattiva giocatore", on_selected=self.__staff_toggle_player))
            .with_entry(Entry.create("6", "Elimina giocatore", on_selected=self.__staff_delete_player))
            .with_entry(Entry.create("7", "Annulla qualsiasi partita", on_selected=self.__staff_cancel_any_match))
            .with_entry(
                Entry.create("8", "Rimuovi qualsiasi iscrizione", on_selected=self.__staff_remove_any_registration)
            )
            .with_entry(Entry.create("0", "Torna al menu principale", is_exit=True))
            .build()
        )
        staff_menu.run()

    def __staff_create_pitch(self) -> None:
        name = self.__read("Nome campo (3-50 caratteri, 0 per annullare)", EntityName)
        if name is None:
            return
        team_size = self.__read("Formato squadra 5/7/8/11 (0 per annullare)", TeamSize.parse)
        if team_size is None:
            return
        price = self.__read("Prezzo per giocatore 4-10 EUR (0 per annullare)", PricePerPlayer.parse)
        if price is None:
            return
        available = self.__read_yes_no("Campo disponibile subito?")
        ok, created = self.__call_api(
            lambda: self.__client.create_pitch(name, team_size, price, available=available)
        )
        if ok:
            print(f"Campo #{created.id} '{created.name}' creato con successo.")

    def __staff_toggle_pitch(self) -> None:
        ok, pitches = self.__call_api(self.__client.list_pitches)
        if not ok:
            return
        if not pitches:
            print("Nessun campo presente.")
            return
        self.__print_pitches(pitches)
        pitch_by_id = {pitch.id: pitch for pitch in pitches}
        pitch_id = self.__read(
            "ID campo da attivare/disattivare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, set(pitch_by_id)),
        )
        if pitch_id is None:
            return
        target = pitch_by_id[pitch_id]
        ok, updated = self.__call_api(
            lambda: self.__client.update_pitch(pitch_id, available=not target.available)
        )
        if ok:
            state_str = "Disponibile" if updated.available else "Non disponibile"
            print(f"Campo #{updated.id} aggiornato: {state_str}.")

    def __staff_delete_pitch(self) -> None:
        ok, pitches = self.__call_api(self.__client.list_pitches)
        if not ok:
            return
        if not pitches:
            print("Nessun campo presente.")
            return
        self.__print_pitches(pitches)
        pitch_id = self.__read(
            "ID campo da eliminare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {p.id for p in pitches}),
        )
        if pitch_id is None:
            return
        ok, _ = self.__call_api(lambda: self.__client.delete_pitch(pitch_id))
        if ok:
            print("Campo eliminato con successo.")

    def __staff_show_players(self) -> None:
        ok, players = self.__call_api(self.__client.list_players)
        if not ok:
            return
        if not players:
            print("Nessun giocatore presente.")
            return
        for player in players:
            status = "Attivo" if player.active else "Disattivato"
            print(f"#{player.id} | {player.name} (@{player.username}) | {status}")

    def __staff_toggle_player(self) -> None:
        ok, players = self.__call_api(self.__client.list_players)
        if not ok:
            return
        if not players:
            print("Nessun giocatore presente.")
            return
        for player in players:
            status = "Attivo" if player.active else "Disattivato"
            print(f"#{player.id} | {player.name} (@{player.username}) | {status}")
        by_id = {player.id: player for player in players}
        player_id = self.__read(
            "ID giocatore da attivare/disattivare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, set(by_id)),
        )
        if player_id is None:
            return
        target = by_id[player_id]
        ok, updated = self.__call_api(
            lambda: self.__client.set_player_active(player_id, not target.active)
        )
        if ok:
            status = "Attivo" if updated.active else "Disattivato"
            print(f"Giocatore #{updated.id} aggiornato: {status}.")

    def __staff_delete_player(self) -> None:
        ok, players = self.__call_api(self.__client.list_players)
        if not ok:
            return
        if not players:
            print("Nessun giocatore presente.")
            return
        for player in players:
            print(f"#{player.id} | {player.name} (@{player.username})")
        player_id = self.__read(
            "ID giocatore da eliminare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {p.id for p in players}),
        )
        if player_id is None:
            return
        ok, _ = self.__call_api(lambda: self.__client.delete_player(player_id))
        if ok:
            print("Giocatore eliminato con successo.")

    def __staff_cancel_any_match(self) -> None:
        ok, data = self.__call_api(
            lambda: (self.__client.list_pitches(), self.__client.list_matches())
        )
        if not ok:
            return
        pitches, matches = data
        if not matches:
            print("Nessuna partita presente.")
            return
        self.__print_matches(matches, {p.id: p for p in pitches})
        match_id = self.__read(
            "ID partita da annullare (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {m.id for m in matches}),
        )
        if match_id is None:
            return
        ok, _ = self.__call_api(lambda: self.__client.cancel_match(match_id))
        if ok:
            print("Partita eliminata dal gestore.")

    def __staff_remove_any_registration(self) -> None:
        ok, matches = self.__call_api(self.__client.list_matches)
        if not ok:
            return
        reg_rows = [
            (reg.id, f"Iscrizione #{reg.id} | {reg.player_name} -> Partita #{match.id} ({match.slot})")
            for match in matches
            for reg in match.registrations
        ]
        if not reg_rows:
            print("Nessuna iscrizione presente.")
            return
        for _, label in reg_rows:
            print(label)
        reg_id = self.__read(
            "ID iscrizione da rimuovere (0 per annullare)",
            lambda raw: self.__parse_id_in_set(raw, {reg_id for reg_id, _ in reg_rows}),
        )
        if reg_id is None:
            return
        ok, _ = self.__call_api(lambda: self.__client.leave_match(reg_id))
        if ok:
            print("Iscrizione rimossa dal gestore.")
