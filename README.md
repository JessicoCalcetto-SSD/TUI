# JessicoCalcetto — Front-end Python TUI

Interfaccia testuale da terminale (**TUI**) per **JessicoCalcetto**, progettata secondo i principi di **Secure Software Design** e collegata alle API REST del back-end Django (`core-api`).

---

## Requisiti

- **Python ≥ 3.12** (testato con Python 3.13)
- Back-end Django avviato su `http://localhost:8000` (o URL personalizzato tramite `JESSICO_API_URL`)

---

## Installazione

### Opzione A — Con `venv` e `pip`
```bash
python3 -m venv venv
venv/bin/pip install -e ".[dev]"
```

### Opzione B — Con Poetry
```bash
poetry install
```

---

## Avvio della TUI

Assicurati che il back-end sia attivo su `http://localhost:8000`, quindi esegui:

```bash
venv/bin/python -m tui
```
*(Con Poetry: `poetry run python -m tui`. Per puntare a un host diverso: `JESSICO_API_URL=http://127.0.0.1:8000/api venv/bin/python -m tui`.)*

---

## Funzionalità Principali

- **Accesso**: Registrazione nuovo giocatore (`POST /api/auth/register/`), Login (`POST /api/auth/login/`) e Logout (`POST /api/auth/logout/`).
- **Area Giocatore**:
  - Visualizzazione campetti e relative capienze/prezzi.
  - Visualizzazione partite con stato derivato (`IN ATTESA` / `CONFERMATO`) e iscritti.
  - Creazione di una nuova prenotazione (slot orari esatti `09:00–22:00`, finestra max `7` giorni) con opzione di iscrizione immediata.
  - Adesione a una partita in attesa, disiscrizione, annullamento di una propria partita futura e visualizzazione profilo (`/api/auth/me/`).
- **Area Gestore (`is_staff == true`)**:
  - Menu dedicato visibile e accessibile solo agli utenti staff.
  - Creazione, attivazione/disattivazione ed eliminazione campetti.
  - Lista, attivazione/disattivazione ed eliminazione giocatori.
  - Annullamento di qualsiasi partita e rimozione di qualsiasi iscrizione.

---

## Test e Coverage (> 90%)

```bash
venv/bin/coverage run -m pytest -v
venv/bin/coverage report -m
```
*(Con Poetry: `poetry run coverage run -m pytest -v && poetry run coverage report -m`.)*

---

## Principi di Secure Software Design Applicati

- **Domain Primitives immutabili (`tui/domain.py`)**: `@dataclass(frozen=True, order=True)` validati a runtime con `valid8` e `typeguard` (`CollectionCheckStrategy.ALL_ITEMS` + `install_import_hook` + `validate_dataclass`), prezzi interi senza `float`, costruttori privati con `InitVar` + `__create_key` (`PricePerPlayer`, `MatchSlot`), validazione reale del calendario e finestra di 7 giorni.
- **Ordine di validazione**: controllo tipo (incluso rifiuto esplicito di `bool` come `int`), lunghezza/intervallo, lessico/sintassi tramite `re.fullmatch` (`validation/regex.py`), semantica di dominio.
- **Gestione sicura dei segreti**: `Password` è un **Read-Once object** (mascherata in `str`/`repr`, non copiabile/serializzabile, consumabile una sola volta tramite `consume()`); `AuthToken` è mascherato e non serializzabile; lettura da terminale con `getpass.getpass`.
- **Menu sicuro (`tui/menu.py`)**: `Menu` costruibile solo tramite `Menu.Builder` fluente e monouso (auto-distruzione in `build()`, chiavi uniche, presenza obbligatoria di un'uscita) senza mai riflettere l'input errato dell'utente.
- **Resilienza e failure handling (`tui/client.py`, `tui/app.py`)**: timeout HTTP espliciti, validazione rigorosa anche dei payload JSON ricevuti dal server, nessun echo dell'input grezzo, boundary globale `try/except` in `App.run()` che stampa solo `'Panic error!'` su `stderr` senza esporre stack trace.
