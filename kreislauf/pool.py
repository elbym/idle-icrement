"""Verbund: Fortschritt mehrerer Rechner über ein Git-Repository teilen.

Jeder Rechner schreibt nur seine eigene Datei ``pool/<id>.json`` in einen
Klon eines gemeinsamen Repositorys und liest die Dateien der anderen. Dadurch
gibt es beim Zusammenführen nie Konflikte.

Der Abgleich läuft in einem Hintergrund-Thread alle ``POOL_INTERVAL``
Sekunden. Das Spiel liest nur den zuletzt gebauten Schnappschuss, pro Bild
läuft also nichts Teures. Fehlt das Netz, die Anmeldung oder ``git``, bleibt
der letzte Schnappschuss gültig; der Fehler wird nur angezeigt.

Dieses Modul kennt das Spiel nicht. ``game.py`` importiert es nicht, die
Oberfläche reicht Einträge und Schnappschüsse weiter.
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import subprocess
import threading
import time
from dataclasses import asdict, dataclass

POOL_DIR = "pool"
POOL_INTERVAL = 300.0           # Sekunden zwischen zwei Abgleichen
ACTIVE_SECONDS = 24 * 3600      # so lange gilt ein Partner nach seinem letzten Eintrag als aktiv
FUTURE_SLACK = 3600             # Uhren dürfen so weit vorgehen
GIT_TIMEOUT = 60                # Sekunden je git-Befehl
PUSH_TRIES = 3
MAX_PROGRESS = 1e9              # unplausibel große Werte werden gekappt
NAME_MAX = 16
ENTRY_VERSION = 1

_ID_RE = re.compile(r"^[0-9a-f]{8}$")


def new_id() -> str:
    """Zufällige Kennung eines Rechners (8 Hex-Zeichen)."""
    return secrets.token_hex(4)


def clean_name(name: str, pool_id: str = "") -> str:
    """Anzeigenamen auf druckbare Zeichen und ``NAME_MAX`` kürzen."""
    name = "".join(ch for ch in str(name) if ch.isprintable()).strip()[:NAME_MAX]
    return name or f"Rechner-{pool_id[:4]}"


@dataclass(frozen=True)
class Entry:
    """Ein Eintrag im Pool: der Stand eines Rechners."""

    id: str
    name: str
    fortschritt: float
    urknalls: int = 0
    spielzeit: float = 0.0
    zeit: float = 0.0           # Unix-Zeit des Eintrags

    def to_dict(self) -> dict:
        return {"v": ENTRY_VERSION, **asdict(self)}


def entry_for(game, now: float | None = None) -> Entry:
    """Eintrag aus einem Spielstand (Duck-Typing: braucht pool_id, pool_name, progress(), …)."""
    return Entry(
        id=game.pool_id,
        name=clean_name(game.pool_name, game.pool_id),
        fortschritt=round(game.progress(), 3),
        urknalls=game.urknalls,
        spielzeit=round(game.total_time, 1),
        zeit=round(time.time() if now is None else now, 1),
    )


def partner_dicts(entries: list[Entry]) -> list[dict]:
    """Schnappschuss in der Form, die ``Game.set_partners`` erwartet."""
    return [{"id": e.id, "name": e.name, "fortschritt": e.fortschritt, "urknalls": e.urknalls, "zeit": e.zeit}
            for e in entries]


def parse_entry(data) -> Entry | None:
    """Eintrag prüfen. Kaputte oder fremde Daten geben ``None``."""
    try:
        pool_id = str(data["id"])
        if not _ID_RE.match(pool_id):
            return None
        progress = float(data["fortschritt"])
        zeit = float(data["zeit"])
        if not (math.isfinite(progress) and math.isfinite(zeit)):
            return None
        return Entry(
            id=pool_id,
            name=clean_name(data.get("name", ""), pool_id),
            fortschritt=max(0.0, min(progress, MAX_PROGRESS)),
            urknalls=max(0, int(data.get("urknalls", 0))),
            spielzeit=max(0.0, float(data.get("spielzeit", 0.0))),
            zeit=zeit,
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def entry_path(root: str, pool_id: str) -> str:
    return os.path.join(root, POOL_DIR, f"{pool_id}.json")


def write_entry(root: str, entry: Entry) -> None:
    """Eigene Datei atomar schreiben."""
    path = entry_path(root, entry.id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entry.to_dict(), f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def read_entries(root: str) -> list[Entry]:
    """Alle gültigen Einträge im Pool-Ordner (die Datei muss zur Kennung passen)."""
    folder = os.path.join(root, POOL_DIR)
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    entries = []
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                entry = parse_entry(json.load(f))
        except (OSError, ValueError):
            continue
        if entry and name == f"{entry.id}.json":
            entries.append(entry)
    return entries


def active_partners(entries: list[Entry], own_id: str, now: float) -> list[Entry]:
    """Andere Rechner mit einem Eintrag aus den letzten ``ACTIVE_SECONDS``."""
    return [e for e in entries
            if e.id != own_id and now - ACTIVE_SECONDS <= e.zeit <= now + FUTURE_SLACK]


class GitError(Exception):
    pass


class Pool:
    """Abgleich mit dem Repository im Hintergrund.

    Benutzung: ``publish(entry)`` übergibt den eigenen Stand (billig, jederzeit),
    ``partners()`` liefert den letzten Schnappschuss der aktiven Partner.
    """

    def __init__(self, root: str, pool_id: str, name: str, interval: float = POOL_INTERVAL, use_git: bool = True):
        self.root = os.path.abspath(os.path.expanduser(root))
        self.id = pool_id
        self.name = clean_name(name, pool_id)
        self.interval = interval
        self.use_git = use_git
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = False
        self._thread: threading.Thread | None = None
        self._entry: Entry | None = None
        self._partners: list[Entry] = []
        self.version = 0                # steigt bei jedem neuen Schnappschuss
        self.last_ok: float | None = None   # Unix-Zeit des letzten erfolgreichen Abgleichs
        self.last_error = ""
        self.busy = False
        self._ident: list[str] | None = None

    # --- Schnittstelle für das Spiel ---------------------------------------
    def publish(self, entry: Entry) -> None:
        with self._lock:
            self._entry = entry

    def partners(self) -> list[Entry]:
        with self._lock:
            return list(self._partners)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="verbund", daemon=True)
        self._thread.start()

    def sync_now(self) -> None:
        self._wake.set()

    def stop(self, timeout: float = 15.0) -> None:
        """Thread beenden; er gleicht vorher ein letztes Mal ab."""
        self._stop = True
        self._wake.set()
        if self._thread:
            self._thread.join(timeout)

    def _loop(self) -> None:
        while True:
            self.sync()
            if self._stop:
                return
            self._wake.wait(self.interval)
            self._wake.clear()

    # --- Abgleich ---------------------------------------------------------------
    def sync(self) -> None:
        """Holen, eigene Datei schreiben, schicken, Schnappschuss bauen."""
        self.busy = True
        error = ""
        try:
            if self.use_git:
                error = self._pull()
            with self._lock:
                entry = self._entry
            if entry:
                write_entry(self.root, entry)
                if self.use_git:
                    # Ein gelungener Push heißt: auf dem neuesten Stand
                    error = self._commit_and_push(entry)
        except OSError as e:
            error = f"Schreiben fehlgeschlagen: {e.strerror or e}"
        except GitError as e:
            error = str(e)
        partners = active_partners(read_entries(self.root), self.id, time.time())
        with self._lock:
            self._partners = partners
            self.version += 1
        self.last_error = error
        if not error:
            self.last_ok = time.time()
        self.busy = False

    def _pull(self) -> str:
        try:
            self._git("pull", "--rebase", "--autostash", "-q")
        except GitError as e:
            return str(e)
        return ""

    def _commit_and_push(self, entry: Entry) -> str:
        rel = os.path.join(POOL_DIR, f"{entry.id}.json")
        self._git("add", "--", rel)
        if self._git("status", "--porcelain", "--", rel, check=False).strip():
            self._git("commit", "-q", "-m", f"Verbund: {self.name}", "--", rel)
        error = ""
        for _ in range(PUSH_TRIES):
            try:
                self._git("push", "-q", "-u", "origin", "HEAD")
                return ""
            except GitError as e:
                error = str(e)
                # Ein anderer Rechner war schneller: neu holen und noch einmal
                if self._pull():
                    break
        return error

    def _git(self, *args: str, check: bool = True) -> str:
        # Nie nach Passwort oder Passphrase fragen: lieber scheitern.
        # Ohne steuerndes Terminal (start_new_session) kann auch ssh nicht fragen.
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        cmd = ["git"]
        if args[0] == "commit":
            cmd += self._identity()
        try:
            res = subprocess.run([*cmd, *args], cwd=self.root, env=env, capture_output=True, text=True,
                                 timeout=GIT_TIMEOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        except FileNotFoundError:
            raise GitError("git nicht gefunden") from None
        except subprocess.TimeoutExpired:
            raise GitError(f"git {args[0]}: Zeitüberschreitung") from None
        except OSError as e:
            raise GitError(f"git {args[0]}: {e.strerror or e}") from None
        if check and res.returncode != 0:
            lines = [ln.strip() for ln in (res.stderr or res.stdout).splitlines() if ln.strip()]
            if any("could not read Username" in ln for ln in lines):
                # HTTPS-Remote ohne gespeicherten Token: SSH-Schlüssel greifen dort nicht
                raise GitError(f"git {args[0]}: HTTPS-Remote, auf SSH umstellen (git@github.com:…)")
            raise GitError(f"git {args[0]}: {lines[0][:70] if lines else 'Fehler ' + str(res.returncode)}")
        return res.stdout

    def _identity(self) -> list[str]:
        """Ersatz-Identität für Commits, nur wenn keine eingerichtet ist."""
        if self._ident is None:
            has = self._git("config", "user.email", check=False).strip()
            self._ident = [] if has else ["-c", f"user.name={self.name}", "-c", "user.email=verbund@kreislauf.invalid"]
        return self._ident
