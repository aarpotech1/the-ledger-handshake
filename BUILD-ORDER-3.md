# BUILD ORDER 3 — THE LEDGER HANDSHAKE: Alerts, Setup Assistant, Code Discipline, Statement and Backup

The finishing order for the house suggestions, built by Ricky 2 on top of the program already standing. Every file below is taken out whole, checked and counted by his Build tab: the Alerts log, the Verifier's code discipline counter, the house statement, the sealed house backup, the Setup Assistant window, their counted tests, and the merged window that carries them all on its tabs.

## file: alerts.py
```python
"""THE LEDGER HANDSHAKE — the Alerts log: every alert kept, with its store and the time it fired.

What the Watch and the bell raise is written here, on the owner's own
device, so no alert is lost when the program closes or the book rests.
Report on change only stands: an alert is written when something moved.
"""

from __future__ import annotations

import datetime
import json
import os

ALERT_KINDS = (
    "payout landed",
    "gate changed",
    "duplicate listing",
    "store dark",
    "price changed",
    "first sale",
    "sale",
)


def default_alerts_path() -> str:
    """The log lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.alerts.json")


def _now_stamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


class Alerts:
    """The saved log of every alert: newest first to the eye, and kept on disk."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_alerts_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self._alerts: list[dict] = []
        for item in data.get("alerts", []):
            if isinstance(item, dict) and str(item.get("message", "")).strip():
                self._alerts.append({
                    "id": int(item.get("id", 0) or 0),
                    "kind": str(item.get("kind", "sale")),
                    "store": str(item.get("store", "")),
                    "message": str(item.get("message", "")),
                    "source": str(item.get("source", "")),
                    "at": str(item.get("at", "")),
                    "read": bool(item.get("read", False)),
                })
        self._next_id = max([alert["id"] for alert in self._alerts] + [0]) + 1

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "ledger-alerts", "version": 1, "alerts": self._alerts}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def add(self, kind: str, store: str, message: str, source: str = "", at: str | None = None) -> dict:
        """Write one alert to the log. The time it fired is kept with it."""
        if kind not in ALERT_KINDS:
            raise ValueError(f"Unknown alert kind: {kind!r}")
        alert = {
            "id": self._next_id,
            "kind": kind,
            "store": str(store or "").strip(),
            "message": str(message or "").strip(),
            "source": str(source or ""),
            "at": str(at or _now_stamp()),
            "read": False,
        }
        if not alert["message"]:
            raise ValueError("An alert carries its message.")
        self._next_id += 1
        self._alerts.append(alert)
        self.save()
        return dict(alert)

    def rows(self) -> list[dict]:
        """Newest first, for the Alerts tab."""
        return [dict(alert) for alert in reversed(self._alerts)]

    def unread(self) -> int:
        return sum(1 for alert in self._alerts if not alert["read"])

    def mark_read(self, alert_id: int) -> None:
        for alert in self._alerts:
            if alert["id"] == alert_id:
                alert["read"] = True
                self.save()
                return

    def mark_all_read(self) -> None:
        for alert in self._alerts:
            alert["read"] = True
        self.save()

    def clear(self) -> None:
        self._alerts = []
        self.save()
```

## file: codes.py
```python
"""THE HANDSHAKE — the Verifier's code discipline: a code requested is a code spent.

Each site that asks for a code allows only so many a day. The counter
keeps requests per site per day, resets at midnight, warns before a
request that would trip the limit, and names the road the code takes
before a code is ever requested.
"""

from __future__ import annotations

import datetime
import json
import os

DEFAULT_DAILY_LIMIT = 5
MAX_DAILY_LIMIT = 50


def default_codes_path() -> str:
    """The counters live beside the health marks, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.codes.json")


def _today(when: datetime.date | None = None) -> str:
    return (when or datetime.date.today()).isoformat()


class CodeDiscipline:
    """Code requests counted per site per day, with each site's own limit."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_codes_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self._rows: dict[str, dict] = {}
        rows = data.get("sites") if isinstance(data.get("sites"), dict) else {}
        for site, row in rows.items():
            if isinstance(row, dict) and str(site).strip():
                self._rows[str(site).strip().lower()] = {
                    "date": str(row.get("date", "")),
                    "count": int(row.get("count", 0) or 0),
                    "limit": int(row.get("limit", DEFAULT_DAILY_LIMIT) or DEFAULT_DAILY_LIMIT),
                }

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "handshake-codes", "version": 1, "sites": self._rows}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def _row(self, site: str, when: datetime.date | None = None) -> dict:
        key = str(site or "").strip().lower()
        if not key:
            raise ValueError("Name the site the code is asked of.")
        row = self._rows.setdefault(key, {"date": _today(when), "count": 0, "limit": DEFAULT_DAILY_LIMIT})
        if row["date"] != _today(when):
            # Midnight: a new day, a fresh count.
            row["date"] = _today(when)
            row["count"] = 0
        return row

    def limit_for(self, site: str) -> int:
        return int(self._row(site)["limit"])

    def set_limit(self, site: str, limit) -> None:
        try:
            value = int(str(limit).strip())
        except (TypeError, ValueError):
            raise ValueError("A daily limit is a whole number (1 to 50).")
        if not 1 <= value <= MAX_DAILY_LIMIT:
            raise ValueError("A daily limit is a whole number (1 to 50).")
        self._row(site)["limit"] = value
        self.save()

    def count_for(self, site: str) -> int:
        return int(self._row(site)["count"])

    def left(self, site: str) -> int:
        row = self._row(site)
        return max(0, row["limit"] - row["count"])

    def warning_for(self, site: str) -> str | None:
        """Plain warning when another request would trip the site's daily limit."""
        row = self._row(site)
        if row["count"] >= row["limit"]:
            return (
                f"{str(site).strip()} has reached its daily limit of {row['limit']} code request(s) — "
                "another request would trip it."
            )
        return None

    def record_request(self, site: str, when: datetime.date | None = None) -> dict:
        """Count one code request for today. Beyond the limit, tripped is True."""
        row = self._row(site, when)
        row["count"] += 1
        self.save()
        return {
            "site": str(site).strip(),
            "count": row["count"],
            "limit": row["limit"],
            "left": max(0, row["limit"] - row["count"]),
            "tripped": row["count"] > row["limit"],
        }


def road_for(entry: dict) -> str:
    """Which road this account's code takes, in plain words, before a code is requested."""
    site = str(entry.get("site", "")).strip() or "This account"
    kind = str(entry.get("sign_in", "")).strip() or "password"
    email = str(entry.get("email", "")).strip()
    linked = str(entry.get("linked_accounts", "")).strip()
    if kind == "code by email":
        road = f"code by email → {email or '(no email written on this entry)'}"
    elif kind == "code by text":
        road = "code by text → the phone on the account"
    elif kind in ("Google", "passkey", "app approval"):
        road = f"signs in by {kind} — no code asked"
    else:
        road = "signs in by password — no code asked"
    if linked:
        road += f" · {linked}"
    return f"{site}: {road}"
```


## file: statement.py
```python
"""THE LEDGER HANDSHAKE — the house statement: one dated Markdown report of the money, with no secrets.

The statement prints the one total, sales and donations in separate columns,
fees next to net, pending payouts with their gates, owner-entered cash in its
own labeled rows, and every store-read figure with its source and the time it
was read. A figure that could not be read says NOT READ. No password and no
key is written in it.
"""

from __future__ import annotations

import datetime

import book as book_mod
import wallet

NOT_READ = "NOT READ"
FIGURE_LABELS = (
    ("listings", "Live listings"),
    ("duplicates", "Duplicate listings flagged"),
    ("traffic", "Traffic (views)"),
    ("sales", "Sales"),
    ("fees", "Fees kept"),
    ("net", "Net"),
    ("payouts", "Pending payouts"),
    ("payout_gate", "Payout gate"),
)
MONEY_KEYS = {"sales", "fees", "net", "payouts"}


def filename(today: datetime.date | None = None) -> str:
    day = (today or datetime.date.today()).isoformat()
    return f"ledger-handshake-statement-{day}.md"


def _text(key: str, value) -> str:
    if key in MONEY_KEYS and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"${float(value):.2f}"
    return str(value)


def build(book_obj, stores_reg, period: str = "all time", today: datetime.date | None = None) -> str:
    """The statement as Markdown: one total, columns apart, every figure with its source and time."""
    data = wallet.totals(book_obj, period, today=today, stores_reg=stores_reg)
    lines = [
        "# THE LEDGER HANDSHAKE — house statement",
        "",
        f"Period: {period} · written {book_mod.now_stamp()}",
        "",
        f"## The house's money: ${data['one_total']:.2f}",
        "",
        "| Column | Amount |",
        "| --- | --- |",
        f"| Sales | ${data['sales']:.2f} |",
        f"| Donations | ${data['donations']:.2f} |",
        f"| Fees kept by stores | ${data['fees']:.2f} |",
        f"| Net | ${data['net']:.2f} |",
        f"| Pending payouts | ${data['pending_payouts']:.2f} |",
        f"| Owner-entered cash | ${data['cash_total']:.2f} |",
        "",
        "Sales and donations are separate columns, always. Owner-entered cash sits in its own row.",
        "",
        "## By store",
        "",
        "| Store | Sales | Donations | Fees | Net | Pending payouts |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for line in data["lines"]:
        lines.append(
            f"| {line['store']} | ${line['sales']:.2f} | ${line['donations']:.2f} | "
            f"${line['fees']:.2f} | ${line['net']:.2f} | ${line.get('pending', 0.0):.2f} |"
        )
    if not data["lines"]:
        lines.append("| (no store figures in this period) | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 |")

    lines += ["", "## Store-read figures, with their source and read time", ""]
    rows = stores_reg.rows() if stores_reg is not None else []
    if not rows:
        lines.append("No store stands in the watch yet — NOT READ.")
    for row in rows:
        reading = row.get("reading") if isinstance(row.get("reading"), dict) else {}
        figures = reading.get("figures") if isinstance(reading.get("figures"), dict) else {}
        if not figures:
            lines.append(f"- {row['name']}: NOT READ")
            continue
        lines.append(
            f"- {row['name']} — read {reading.get('read_at', NOT_READ)} · source {reading.get('source', NOT_READ)} "
            f"· health {row.get('flag', NOT_READ)}"
        )
        for key, label in FIGURE_LABELS:
            figure = figures.get(key)
            if isinstance(figure, dict):
                lines.append(
                    f"  - {label}: {_text(key, figure.get('value'))} — source {figure.get('source', NOT_READ)}, "
                    f"read {figure.get('read_at', NOT_READ)}"
                )
            else:
                lines.append(f"  - {label}: NOT READ")

    lines += ["", "## Pending payouts and their gates", ""]
    if data["pending_rows"]:
        for row in data["pending_rows"]:
            lines.append(
                f"- {row['store']}: ${row['pending']:.2f} — gate: {row['gate']} "
                f"(source {row['source']}, read {row['read_at']})"
            )
    else:
        lines.append("No pending payout was read on any store — NOT READ where a store stood unread.")

    lines += ["", "## Owner-entered cash positions (by hand, marked OWNER-ENTERED)", ""]
    if data["cash"]:
        lines += ["| Where | Amount | Entered |", "| --- | --- | --- |"]
        for row in data["cash"]:
            lines.append(f"| {row['label']} | ${row['amount']:.2f} | {row['read_at']} |")
    else:
        lines.append("None entered in this period.")
    lines += [
        "",
        "No password and no key is written in this statement. Every store-read figure names its source and the time it was read.",
        "",
    ]
    return "\n".join(lines)
```

## file: backup.py
```python
"""THE LEDGER HANDSHAKE — the house backup: one sealed file for everything the house keeps.

The vault, the ledger book, the stores with their last readings, the Watch
settings, the health marks and the alert log go into one file, sealed with
the master password under AES-256-GCM. Another device opens it with the same
master password — or not at all. Nothing here is readable without it.
"""

from __future__ import annotations

import base64
import json
import os
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import vault as vault_mod

FORMAT_NAME = "ledger-handshake-backup"
FORMAT_VERSION = 1
CIPHER_NAME = "aes-256-gcm"
KDF_NAME = "pbkdf2-hmac-sha256"
_AAD = b"ledger-handshake-backup-v1"
BACKUP_NAME = "ledger-handshake-backup.handshake"

# The house files carried in the backup, by part name and path key.
PARTS = (
    ("vault", "vault"),
    ("book", "book"),
    ("stores", "stores"),
    ("watch", "watch"),
    ("health", "health"),
    ("alerts", "alerts"),
)


class BackupError(Exception):
    """The backup could not be sealed, or does not open under that master password."""


def default_backup_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), BACKUP_NAME)


def _b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(str(text).encode("ascii"))


def _read_json(path: str | None) -> dict:
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: str, data: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
    os.replace(temporary, path)


def gather(paths: dict) -> dict:
    """Read the house files as they stand into one payload."""
    parts: dict = {}
    for name, key in PARTS:
        path = paths.get(key)
        parts[name] = _read_json(path) if path else {}
    return parts


def seal(master_password: str, parts: dict) -> dict:
    """Seal the payload under the master password, in memory only."""
    if not master_password:
        raise BackupError("Enter the vault's master password to seal the backup.")
    salt = secrets.token_bytes(vault_mod.SALT_BYTES)
    iterations = vault_mod.KDF_ITERATIONS
    key = vault_mod.derive_key(master_password, salt, iterations)
    nonce = secrets.token_bytes(vault_mod.NONCE_BYTES)
    plaintext = json.dumps(parts, ensure_ascii=False).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _AAD)
    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "kdf": {"name": KDF_NAME, "iterations": iterations, "salt": _b64e(salt)},
        "cipher": CIPHER_NAME,
        "nonce": _b64e(nonce),
        "ciphertext": _b64e(ciphertext),
    }


def unseal(master_password: str, envelope: dict) -> dict:
    """Open a backup envelope with the master password. Wrong password = BackupError, no partial read."""
    if not isinstance(envelope, dict) or envelope.get("format") != FORMAT_NAME:
        raise BackupError("This file is not a Ledger Handshake backup.")
    if envelope.get("version") != FORMAT_VERSION:
        raise BackupError(f"Unsupported backup version: {envelope.get('version')!r}")
    if envelope.get("cipher") != CIPHER_NAME:
        raise BackupError("Unsupported backup cipher.")
    try:
        kdf = envelope["kdf"]
        if not isinstance(kdf, dict) or kdf.get("name") != KDF_NAME:
            raise BackupError("Unsupported backup key derivation.")
        salt = _b64d(kdf["salt"])
        iterations = int(kdf["iterations"])
        nonce = _b64d(envelope["nonce"])
        ciphertext = _b64d(envelope["ciphertext"])
    except BackupError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise BackupError(f"The backup file is damaged: {exc}") from exc
    if iterations < 1:
        raise BackupError("The backup file has an invalid key derivation count.")
    if not master_password:
        raise BackupError("Enter the master password to open the backup.")
    try:
        key = vault_mod.derive_key(master_password, salt, iterations)
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, _AAD)
    except InvalidTag:
        raise BackupError("Wrong master password — the backup did not open. Nothing was changed.")
    except ValueError as exc:
        raise BackupError(f"The backup file is damaged: {exc}") from exc
    try:
        parts = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError(f"The backup contents are damaged: {exc}") from exc
    if not isinstance(parts, dict):
        raise BackupError("The backup contents are damaged.")
    return parts


def write_backup(path: str, master_password: str, parts: dict) -> str:
    """Write the sealed backup file, whole, in one move. Returns the path written."""
    envelope = seal(master_password, parts)
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(envelope, handle, indent=2)
    os.replace(temporary, path)
    return path


def restore(path: str, master_password: str, paths: dict) -> dict:
    """Open the backup first, then write every file whole. A file that does not open changes nothing."""
    if not os.path.exists(path):
        raise BackupError(f"No backup file stands at {path}.")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            envelope = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"The backup file could not be read: {exc}") from exc
    parts = unseal(master_password, envelope)

    written = 0
    for name, key in PARTS:
        target = paths.get(key)
        if target and isinstance(parts.get(name), dict) and parts[name]:
            _write_json(target, parts[name])
            written += 1

    book_part = parts.get("book") if isinstance(parts.get("book"), dict) else {}
    stores_part = parts.get("stores") if isinstance(parts.get("stores"), dict) else {}
    health_part = parts.get("health") if isinstance(parts.get("health"), dict) else {}
    alerts_part = parts.get("alerts") if isinstance(parts.get("alerts"), dict) else {}
    return {
        "written": written,
        "records": len(book_part.get("records", []) or []) + len(book_part.get("cash", []) or []),
        "stores": len(stores_part.get("stores", []) or []),
        "rejected": len(health_part.get("rejected", {}) or {}),
        "alerts": len(alerts_part.get("alerts", []) or []),
        "watch": bool(parts.get("watch")),
    }
```


## file: setup_assistant.py
```python
"""THE HANDSHAKE — the Setup Assistant: the guided first-run road, site by site.

One window walks the owner through making the vault, choosing a second
gate, and adding accounts site by site — site, username, password or token,
the email the account hangs on, how it signs in, and linked accounts —
building the Account Map as he goes. No step hidden, and plain words on
what each step is for and what can be left for later.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import vault

BG = "#f4efe2"
PANEL = "#fffdf7"
INK = "#1b1b1b"
MUTED = "#5a5445"
ACCENT = "#7a1f1f"
LINE = "#c9bfa8"

STEPS = ("Make the vault", "Second gate", "Add your accounts", "Done")


class SetupAssistant:
    """The assistant window, opened from the Vault tab — first run or any time after."""

    def __init__(self, face):
        self.face = face
        self.step = 0
        self.added: list[dict] = []
        self.dialog = tk.Toplevel(face.root)
        self.dialog.title("THE HANDSHAKE — Setup Assistant")
        self.dialog.configure(bg=BG)
        self.dialog.transient(face.root)
        self.dialog.geometry("780x680")
        try:
            self.dialog.grab_set()
        except tk.TclError:
            pass
        self.dialog.protocol("WM_DELETE_WINDOW", self.close)
        self.dialog.bind("<Escape>", lambda event: self.close())

        tk.Label(self.dialog, text="The Setup Assistant", font=face.font(22, "bold"), bg=BG, fg=INK).pack(
            anchor="w", padx=20, pady=(14, 0)
        )
        tk.Label(
            self.dialog, text="The same setup work done by hand, made into a road any man can walk.",
            font=face.font(13), bg=BG, fg=MUTED,
        ).pack(anchor="w", padx=20)
        self.stepper = tk.Frame(self.dialog, bg=BG)
        self.stepper.pack(fill="x", padx=20, pady=(8, 4))
        self.card = tk.Frame(self.dialog, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        self.card.pack(fill="both", expand=True, padx=20, pady=(6, 8))
        buttons = tk.Frame(self.dialog, bg=BG)
        buttons.pack(fill="x", padx=20, pady=(0, 14))
        self.back_btn = tk.Button(
            buttons, text="Back", font=face.font(14, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=16, pady=8, relief="raised", bd=2,
            cursor="hand2", command=self.back,
        )
        self.back_btn.pack(side="left")
        self.next_btn = tk.Button(
            buttons, text="Next", font=face.font(15, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=18, pady=8,
            relief="raised", bd=3, cursor="hand2", command=self.next,
        )
        self.next_btn.pack(side="right")
        self.render()

    # -- pieces ----------------------------------------------------------

    def _text(self, text: str) -> None:
        tk.Label(
            self.card, text=text, font=self.face.font(13), bg=PANEL, fg=MUTED,
            justify="left", wraplength=690, anchor="w",
        ).pack(anchor="w", padx=24, pady=(4, 4))

    def _heading(self, title: str, intro: str) -> None:
        tk.Label(self.card, text=title, font=self.face.font(19, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=24, pady=(18, 2)
        )
        self._text(intro)

    def _entry(self, label: str, var: tk.StringVar, mask: bool = False) -> None:
        tk.Label(self.card, text=label, font=self.face.font(13, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=24, pady=(6, 0)
        )
        tk.Entry(
            self.card, textvariable=var, show="\u2022" if mask else "", font=self.face.font(15),
            width=46, bg="#ffffff", fg=INK,
        ).pack(anchor="w", padx=24, pady=(2, 2))

    def _button(self, text: str, command) -> None:
        tk.Button(
            self.card, text=text, font=self.face.font(14, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=14, pady=7,
            relief="raised", bd=3, cursor="hand2", command=command,
        ).pack(anchor="w", padx=24, pady=(8, 6))

    # -- the road --------------------------------------------------------

    def render(self) -> None:
        for child in self.stepper.winfo_children():
            child.destroy()
        for index, name in enumerate(STEPS):
            tk.Label(
                self.stepper, text=f"{index + 1}. {name}",
                font=self.face.font(12, "bold" if index == self.step else "normal"),
                bg=BG, fg=ACCENT if index == self.step else MUTED,
            ).pack(side="left", padx=(0, 12))
        for child in self.card.winfo_children():
            child.destroy()
        self.back_btn.config(state="normal" if self.step > 0 else "disabled")
        self.next_btn.config(text="Finish" if self.step == len(STEPS) - 1 else "Next")
        if self.step == 0:
            self._step_vault()
        elif self.step == 1:
            self._step_gate()
        elif self.step == 2:
            self._step_accounts()
        else:
            self._step_done()

    def back(self) -> None:
        if self.step > 0:
            self.step -= 1
            self.render()

    def next(self) -> None:
        if self.step < len(STEPS) - 1:
            self.step += 1
            self.render()
            return
        self.close()
        self.face.show_health_tab()
        self.face.sound("ok")
        self.face._say("Setup finished — the Account Map stands on the Health tab.")

    def close(self) -> None:
        try:
            self.dialog.grab_release()
        except tk.TclError:
            pass
        self.dialog.destroy()

    # -- step 1: the vault ----------------------------------------------

    def _step_vault(self) -> None:
        if self.face.vault.is_open:
            self._heading("Step 1 — The vault is open", "Everything added from here is saved encrypted on this device. Nothing phones home.")
            return
        if self.face.vault.exists:
            self._heading(
                "Step 1 — Open the vault",
                "Turn the vault ON with your master password. It is never stored anywhere — it is the only key. A wrong password leaves the file shut.",
            )
            self.pw = tk.StringVar()
            self._entry("Master password", self.pw, mask=True)
            self._button("Open the Vault", self._open_vault)
            return
        self._heading(
            "Step 1 — Make the vault",
            "Choose one master password. It is never stored anywhere — write it down and keep it in your house. If it is lost, the file does not open.",
        )
        self.pw = tk.StringVar()
        self.pw2 = tk.StringVar()
        self._entry("Master password", self.pw, mask=True)
        self._entry("Type it once more to be sure", self.pw2, mask=True)
        self._button("Create the Vault", self._create_vault)

    def _create_vault(self) -> None:
        password = self.pw.get()
        if not password:
            messagebox.showinfo("THE HANDSHAKE — Setup Assistant", "Choose a master password first.", parent=self.dialog)
            return
        if password != self.pw2.get():
            messagebox.showinfo("THE HANDSHAKE — Setup Assistant", "The two master passwords do not match.", parent=self.dialog)
            return
        try:
            self.face.vault.create(password)
        except vault.VaultError as exc:
            messagebox.showerror("THE HANDSHAKE — Setup Assistant", str(exc), parent=self.dialog)
            return
        self.face._refresh_all()
        self.face.sound("ok")
        self.render()

    def _open_vault(self) -> None:
        try:
            challenge = self.face.verifier.begin(self.pw.get())
        except vault.VaultError as exc:
            messagebox.showerror("THE HANDSHAKE — Setup Assistant", str(exc), parent=self.dialog)
            return
        if challenge is not None:
            messagebox.showinfo(
                "THE HANDSHAKE — Setup Assistant",
                "The master password was right, and the second gate stands before the vault.\n\n"
                "Answer it on the Vault tab, then open the Setup Assistant again to carry on.",
                parent=self.dialog,
            )
            return
        self.face._refresh_all()
        self.face.sound("ok")
        self.render()

    # -- step 2: the second gate ----------------------------------------

    def _step_gate(self) -> None:
        self._heading(
            "Step 2 — The second gate",
            "After the master password, the Verifier can ask one more proof before the vault opens: security questions, a one-time code list, or a local confirm code for a second device. Set it now or leave it for later — the open vault can change it any time.",
        )
        if not self.face.vault.is_open:
            self._text("Open the vault in Step 1 first — the gate lives inside the encrypted vault.")
            return
        self._text(f"Right now: {self.face.verifier.description()}.")
        self._button("Set the Second Gate…", self.face._gate_dialog)

    # -- step 3: the accounts -------------------------------------------

    def _step_accounts(self) -> None:
        self._heading(
            "Step 3 — Add your accounts",
            "One account at a time, site by site. The Account Map is built as you go. Add the stores first (Gumroad, eBay) with their API token as the password, then every account you sign in to. Anything can be left for later.",
        )
        if not self.face.vault.is_open:
            self._text("Open the vault in Step 1 first — accounts are saved encrypted inside it.")
            return
        for item in self.added:
            self._text(f"Added: {item['site'] or item['username']} — {item['username'] or '(no username)'}")
        self.fields = {
            "site": tk.StringVar(),
            "username": tk.StringVar(),
            "password": tk.StringVar(),
            "email": tk.StringVar(),
            "linked_accounts": tk.StringVar(),
        }
        self.sign_in_var = tk.StringVar(value=vault.SIGN_IN_OPTIONS[0])
        self._entry("Site (e.g. Gumroad, github.com)", self.fields["site"])
        self._entry("Username", self.fields["username"])
        self._entry("Password or API token", self.fields["password"])
        self._entry("Email the account hangs on", self.fields["email"])
        tk.Label(self.card, text="How it signs in", font=self.face.font(13, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=24, pady=(6, 0)
        )
        ttk.Combobox(
            self.card, textvariable=self.sign_in_var, values=vault.SIGN_IN_OPTIONS, state="readonly",
            font=self.face.font(14), width=36,
        ).pack(anchor="w", padx=24, pady=(2, 2))
        self._entry("Linked accounts (e.g. itch.io signs in through GitHub aarpoman1)", self.fields["linked_accounts"])
        self._button("+ Add this account", self._add_account)

    def _add_account(self) -> None:
        data = {key: var.get() for key, var in self.fields.items()}
        if not data["site"].strip() and not data["username"].strip():
            messagebox.showinfo(
                "THE HANDSHAKE — Setup Assistant", "Add at least a site or a username.", parent=self.dialog
            )
            return
        data["sign_in"] = self.sign_in_var.get()
        data["last_verified"] = vault.today()
        data["notes"] = ""
        try:
            self.face.vault.add_entry(data)
        except vault.VaultError as exc:
            messagebox.showerror("THE HANDSHAKE — Setup Assistant", str(exc), parent=self.dialog)
            return
        self.added.append({"site": data["site"].strip(), "username": data["username"].strip(), "sign_in": data["sign_in"]})
        self.face._refresh_all()
        self.face.sound("ok")
        self.render()

    # -- step 4: done ----------------------------------------------------

    def _step_done(self) -> None:
        self._heading("Step 4 — Done", "Everything stands on this device, sealed in the vault. Here is what the road built.")
        if self.added:
            for item in self.added:
                self._text(f"Added: {item['site'] or item['username']} — {item['username'] or '(no username)'} — signs in by {item['sign_in']}")
        else:
            self._text("No account was added in this pass — they can be added on the Vault tab any time.")
        if self.face.vault.is_open:
            self._text(f"Vault: open · second gate: {self.face.verifier.description()}.")
        else:
            self._text("Vault: sealed — open it on the Vault tab.")
        self._text("Press Finish to see the Account Map on the Health tab.")
```


## file: tests/test_house.py
```python
"""Tests for the Alerts log, code discipline, house statement and backup — counted and reported.

Run:  python3 tests/test_house.py
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import alerts  # noqa: E402
import backup  # noqa: E402
import book  # noqa: E402
import codes  # noqa: E402
import health  # noqa: E402
import statement  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402
import watch  # noqa: E402

DAY = datetime.date(2026, 12, 29)
STAMP = "2026-12-29 09:46"


class AlertsTests(unittest.TestCase):
    def test_alerts_are_saved_and_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.alerts.json")
            log = alerts.Alerts(path)
            log.add("first sale", "Gumroad", "Gumroad: FIRST SALE — Total Defrag — $5.00", "Gumroad API", at=STAMP)
            log.add("gate changed", "eBay", "eBay: payout gate changed — hold → open", "eBay API", at="2026-12-29 10:00")
            self.assertEqual(log.unread(), 2)
            rows = log.rows()
            self.assertEqual([row["kind"] for row in rows], ["gate changed", "first sale"])

            again = alerts.Alerts(path)
            self.assertEqual(len(again.rows()), 2)
            self.assertEqual(again.rows()[1]["message"], "Gumroad: FIRST SALE — Total Defrag — $5.00")
            self.assertEqual(again.rows()[1]["source"], "Gumroad API")

            again.mark_read(again.rows()[0]["id"])
            self.assertEqual(again.unread(), 1)
            again.mark_all_read()
            self.assertEqual(again.unread(), 0)
            again.clear()
            self.assertEqual(alerts.Alerts(path).rows(), [])

    def test_unknown_kind_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = alerts.Alerts(os.path.join(tmp, "a.json"))
            with self.assertRaises(ValueError):
                log.add("not a kind", "Gumroad", "something")


class CodeDisciplineTests(unittest.TestCase):
    def test_counts_reset_at_midnight_and_limit_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "handshake.codes.json")
            counter = codes.CodeDiscipline(path)
            self.assertEqual(counter.limit_for("microsoft.com"), codes.DEFAULT_DAILY_LIMIT)
            counter.set_limit("microsoft.com", 2)
            self.assertIsNone(counter.warning_for("microsoft.com"))
            counter.record_request("microsoft.com", when=DAY)
            self.assertEqual(counter.left("microsoft.com"), 1)
            self.assertIsNone(counter.warning_for("microsoft.com"))
            counter.record_request("microsoft.com", when=DAY)
            self.assertEqual(counter.left("microsoft.com"), 0)
            self.assertIn("daily limit of 2", counter.warning_for("microsoft.com"))
            tripped = counter.record_request("microsoft.com", when=DAY)
            self.assertTrue(tripped["tripped"])
            tomorrow = counter.record_request("microsoft.com", when=datetime.date(2026, 12, 30))
            self.assertEqual(tomorrow["count"], 1)
            self.assertFalse(tomorrow["tripped"])
            with self.assertRaises(ValueError):
                counter.set_limit("microsoft.com", 0)
            with self.assertRaises(ValueError):
                counter.set_limit("microsoft.com", 99)

    def test_code_road_named_before_a_code_is_asked(self) -> None:
        entry = {"site": "github.com", "username": "aarpotech1", "email": "rick@example.com",
                 "sign_in": "code by email", "linked_accounts": ""}
        road = codes.road_for(entry)
        self.assertIn("code by email", road)
        self.assertIn("rick@example.com", road)
        google = codes.road_for({"site": "itch.io", "sign_in": "Google", "linked_accounts": "through GitHub aarpoman1"})
        self.assertIn("signs in by Google", google)
        self.assertIn("through GitHub aarpoman1", google)


class StatementTests(unittest.TestCase):
    def test_statement_prints_every_figure_with_source_and_no_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry = stores.Stores(os.path.join(tmp, "stores.json"))
            registry.add("Gumroad")
            registry.add("eBay")
            registry.set_reading("Gumroad", {
                "read_at": STAMP,
                "source": "Gumroad API",
                "figures": {
                    "sales": {"value": 5.0, "source": "Gumroad API", "read_at": STAMP},
                    "payouts": {"value": 12.5, "source": "Gumroad API", "read_at": STAMP},
                    "payout_gate": {"value": "hold — tax form outstanding", "source": "Gumroad API", "read_at": STAMP},
                },
                "notes": [],
            })
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
            ledger.record("Gumroad", "tip jar", 20.0, 1.0, kind="donation", read_at="2026-12-29 10:00")
            ledger.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")

            text = statement.build(ledger, registry, "all time", today=DAY)
            self.assertIn("The house's money: $136.00", text)
            self.assertIn("| Sales | $5.00 |", text)
            self.assertIn("| Donations | $20.00 |", text)
            self.assertIn("| Pending payouts | $12.50 |", text)
            self.assertIn("| Owner-entered cash | $100.00 |", text)
            self.assertIn("Gumroad — read 2026-12-29 09:46 · source Gumroad API", text)
            self.assertIn("Sales: $5.00 — source Gumroad API, read 2026-12-29 09:46", text)
            self.assertIn("eBay: NOT READ", text)
            self.assertIn("hold — tax form outstanding", text)
            self.assertIn("| Cash App | $100.00 | 2026-12-29 11:00 |", text)
            self.assertIn("No password and no key is written in this statement.", text)
            self.assertEqual(statement.filename(DAY), "ledger-handshake-statement-2026-12-29.md")


class BackupTests(unittest.TestCase):
    def test_backup_seals_and_restores_the_whole_house(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = {
                "vault": os.path.join(tmp, "handshake.vault"),
                "book": os.path.join(tmp, "ledger.book.json"),
                "stores": os.path.join(tmp, "ledger.stores.json"),
                "watch": os.path.join(tmp, "ledger.watch.json"),
                "health": os.path.join(tmp, "handshake.health.json"),
                "alerts": os.path.join(tmp, "ledger.alerts.json"),
            }
            v = vault.Vault(source["vault"])
            v.create("master-password-1")
            entry = vault.blank_entry()
            entry.update({"site": "Gumroad", "username": "aarpotech1", "password": "gum-key-1"})
            v.add_entry(entry)
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, read_at="2026-12-29 09:00")
            book.save_book(ledger, source["book"])
            registry = stores.Stores(source["stores"])
            registry.add("Gumroad")
            w = watch.Watch(source["watch"])
            w.set_sweep_at("07:30")
            h = health.Health(source["health"])
            h.mark_rejected("github.com")
            log = alerts.Alerts(source["alerts"])
            log.add("first sale", "Gumroad", "Gumroad: FIRST SALE — Total Defrag — $5.00", "Gumroad API")

            archive = os.path.join(tmp, "house.handshake")
            backup.write_backup(archive, "master-password-1", backup.gather(source))
            raw = open(archive, "r", encoding="utf-8").read()
            self.assertNotIn("gum-key-1", raw)
            self.assertNotIn("Gumroad", raw)
            self.assertIn("ledger-handshake-backup", raw)

            target = {
                "vault": os.path.join(tmp, "new", "handshake.vault"),
                "book": os.path.join(tmp, "new", "ledger.book.json"),
                "stores": os.path.join(tmp, "new", "ledger.stores.json"),
                "watch": os.path.join(tmp, "new", "ledger.watch.json"),
                "health": os.path.join(tmp, "new", "handshake.health.json"),
                "alerts": os.path.join(tmp, "new", "ledger.alerts.json"),
            }
            summary = backup.restore(archive, "master-password-1", target)
            self.assertEqual(summary["written"], 6)
            self.assertEqual(summary["records"], 1)
            self.assertEqual(summary["stores"], 1)
            self.assertEqual(summary["rejected"], 1)
            self.assertEqual(summary["alerts"], 1)
            restored_vault = vault.Vault(target["vault"])
            restored_vault.open("master-password-1")
            self.assertEqual(restored_vault.entries[0]["password"], "gum-key-1")
            self.assertEqual(len(book.load_book(target["book"]).records()), 1)
            self.assertEqual(watch.Watch(target["watch"]).sweep_at, "07:30")
            self.assertTrue(health.Health(target["health"]).is_rejected("github.com"))
            self.assertEqual(len(alerts.Alerts(target["alerts"]).rows()), 1)

    def test_wrong_password_changes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = {key: os.path.join(tmp, f"src-{key}.json") for key in ("vault", "book", "stores", "watch", "health", "alerts")}
            target = {key: os.path.join(tmp, "out", f"{key}.json") for key in source}
            ledger = book.Book()
            ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, read_at="2026-12-29 09:00")
            book.save_book(ledger, source["book"])
            archive = os.path.join(tmp, "house.handshake")
            backup.write_backup(archive, "master-password-1", backup.gather(source))
            with self.assertRaises(backup.BackupError):
                backup.restore(archive, "not-the-password", target)
            self.assertFalse(os.path.exists(target["book"]))
            with open(archive, "r", encoding="utf-8") as handle:
                envelope = json.load(handle)
            with self.assertRaises(backup.BackupError):
                backup.unseal("not-the-password", envelope)
            with self.assertRaises(backup.BackupError):
                backup.unseal("master-password-1", {"format": "something else"})


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for case in (AlertsTests, CodeDisciplineTests, StatementTests, BackupTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — house tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
```


## file: face.py
```python
"""THE LEDGER HANDSHAKE — the face: one window for the money and the keys.

Big readable type. The master ON/OFF switch. Sounds for every action. Honest
labels: a store that cannot take money is flagged CANNOT SELL, a figure that
was not read says NOT READ. Never a dead button.

The Ledger counts the money; the Handshake keeps the keys the Ledger asks for.

Run:  python3 face.py [vault file path]
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import alerts
import backup
import bell
import book
import codes
import ebay
import gumroad
import handshake_bridge
import health
import setup_assistant
import statement
import stores
import vault
import verifier
import wallet
import watch

BG = "#f4efe2"
PANEL = "#fffdf7"
INK = "#1b1b1b"
MUTED = "#5a5445"
ACCENT = "#7a1f1f"
LINE = "#c9bfa8"
SWITCH_OFF = "#e2dac6"
SWITCH_ON = "#cfe6c4"


def _family() -> str:
    if sys.platform.startswith("win"):
        return "Segoe UI"
    if sys.platform == "darwin":
        return "Helvetica"
    return "DejaVu Sans"


class LedgerHandshakeFace:
    """The window: the switch, the wallet, the stores, the vault and the health check."""

    READERS = (("Gumroad", gumroad), ("eBay", ebay))

    def __init__(self, root: tk.Tk, vault_path: str | None = None,
                 book_path: str | None = None, stores_path: str | None = None,
                 health_path: str | None = None):
        self.root = root
        self.vault = vault.Vault(vault_path)
        self.verifier = verifier.Verifier(self.vault)
        try:
            self.book = book.load_book(book_path)
        except book.BookError:
            self.book = book.Book()
        self.book_path = book_path
        self.stores = stores.Stores(stores_path)
        self.health = health.Health(health_path)
        self.bell = bell.Bell(self._ring)
        self.watch = watch.Watch()
        self.alert_log = alerts.Alerts()
        self.codes = codes.CodeDiscipline()
        self.selected_index: int | None = None
        self.form_vars: dict[str, tk.StringVar] = {}
        self.gate_vars: list[tk.StringVar] = []
        self.gate_kind: str | None = None
        self.period_var = tk.StringVar(value=wallet.PERIODS[-1])
        self.is_on = False

        root.title("THE LEDGER HANDSHAKE — Every dollar counted, every key kept")
        root.geometry("1120x760")
        root.minsize(960, 680)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        style = ttk.Style()
        try:
            style.configure("TCombobox", font=self.font(14))
        except tk.TclError:
            pass

        self.status_var = tk.StringVar(
            value="The book rests. Turn the switch ON to read the stores and count the money."
        )
        self._build_header()
        self._build_status_bar()
        self.body = tk.Frame(root, bg=BG)
        self.body.pack(fill="both", expand=True, padx=18, pady=(4, 8))
        self._build_resting()
        self._build_tabs()
        self._show_resting()
        self.root.after(30000, self._watch_tick)

    # -- helpers ---------------------------------------------------------

    def font(self, size: int, weight: str = "normal") -> tuple:
        return (_family(), size, weight)

    def _bell_once(self) -> None:
        try:
            self.root.bell()
        except tk.TclError:
            pass

    def _ring(self, loud: bool) -> None:
        """The bell: once for a sale, thrice for the first sale on a store."""
        self._bell_once()
        if loud:
            self.root.after(140, self._bell_once)
            self.root.after(280, self._bell_once)

    def sound(self, kind: str = "ok") -> None:
        self._bell_once()
        if kind == "error":
            self.root.after(140, self._bell_once)

    def _say(self, text: str) -> None:
        self.status_var.set(text)

    # -- header and status bar ------------------------------------------

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(header, text="THE LEDGER HANDSHAKE", font=self.font(24, "bold"), bg=BG, fg=INK).pack(side="left")
        tk.Label(header, text="The money and the keys, on your device", font=self.font(13), bg=BG, fg=MUTED).pack(
            side="left", padx=(14, 0), pady=(8, 0)
        )
        self.switch_btn = tk.Button(
            header, text="OFF — the book rests", font=self.font(16, "bold"), bg=SWITCH_OFF, fg=INK,
            activebackground="#d6cdb6", relief="raised", bd=3, padx=18, pady=8, cursor="hand2",
            command=self.toggle_switch,
        )
        self.switch_btn.pack(side="right")

    def _build_status_bar(self) -> None:
        bar = tk.Frame(self.root, bg="#e8e0cd", highlightbackground=LINE, highlightthickness=1)
        bar.pack(side="bottom", fill="x")
        tk.Label(
            bar, textvariable=self.status_var, font=self.font(14), bg="#e8e0cd", fg=INK,
            anchor="w", padx=12, pady=8,
        ).pack(fill="x")

    # -- the resting face (switch OFF) ----------------------------------

    def _build_resting(self) -> None:
        self.rest_frame = tk.Frame(self.body, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        tk.Label(self.rest_frame, text="The book rests", font=self.font(24, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=28, pady=(28, 8)
        )
        tk.Label(
            self.rest_frame,
            text=(
                "The switch is OFF: no store is read, no sweep runs, the book simply rests, the vault is sealed. "
                "Turn it ON to see the wallet, the stores, the vault and the health check."
            ),
            font=self.font(16), bg=PANEL, fg=MUTED, justify="left", wraplength=820,
        ).pack(anchor="w", padx=28, pady=(0, 28))

    def _show_resting(self) -> None:
        self.notebook.pack_forget()
        self.rest_frame.pack(fill="both", expand=True)
        self.switch_btn.config(text="OFF — the book rests", bg=SWITCH_OFF)

    def toggle_switch(self) -> None:
        if self.is_on:
            self.vault.seal()
            self.verifier.cancel()
            self.selected_index = None
            self.is_on = False
            self._show_resting()
            self.sound("ok")
            self._say("The book rests. OFF means nothing is read and nothing is written.")
            return
        self.is_on = True
        self.rest_frame.pack_forget()
        self.notebook.pack(fill="both", expand=True)
        self.switch_btn.config(text="ON — the book is open", bg=SWITCH_ON)
        self._refresh_all()
        self.sound("tap")
        self._say("ON. The wallet counts, the stores stand on one page, the Handshake keeps the keys.")
        self.root.after(300, self._on_open_read)

    # -- the tabs --------------------------------------------------------

    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self.body)
        self.tab_wallet = tk.Frame(self.notebook, bg=BG)
        self.tab_stores = tk.Frame(self.notebook, bg=BG)
        self.tab_vault = tk.Frame(self.notebook, bg=BG)
        self.tab_health = tk.Frame(self.notebook, bg=BG)
        self.tab_alerts = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.tab_wallet, text="Wallet")
        self.notebook.add(self.tab_stores, text="Stores")
        self.notebook.add(self.tab_vault, text="Vault")
        self.notebook.add(self.tab_health, text="Health")
        self.notebook.add(self.tab_alerts, text="Alerts")
        self._build_wallet_tab()
        self._build_stores_tab()
        self._build_vault_tab()
        self._build_health_tab()
        self._build_alerts_tab()
        self.notebook.bind("<<NotebookTabChanged>>", lambda event: self._refresh_all())

    def _make_tree(self, parent, columns, headings, height=6):
        frame = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        frame.pack(fill="both", expand=True, pady=(4, 0))
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height)
        for column, heading in zip(columns, headings):
            tree.heading(column, text=heading)
            tree.column(column, width=max(86, 680 // len(columns)), anchor="w")
        tree.pack(fill="both", expand=True)
        return tree

    # -- the wallet tab --------------------------------------------------

    def _build_wallet_tab(self) -> None:
        top = tk.Frame(self.tab_wallet, bg=BG)
        top.pack(fill="x", pady=(12, 6))
        tk.Label(top, text="The Wallet", font=self.font(20, "bold"), bg=BG, fg=INK).pack(side="left")
        for index, period in enumerate(wallet.PERIODS):
            tk.Radiobutton(
                top, text=period, value=period, variable=self.period_var, font=self.font(14),
                bg=BG, fg=INK, activebackground=BG, selectcolor=PANEL, command=self._refresh_wallet,
            ).pack(side="left", padx=(12 if index == 0 else 4, 0))
        tk.Button(
            top, text="Export statement", font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=8, pady=5, relief="raised", bd=2,
            cursor="hand2", command=self._export_statement,
        ).pack(side="right")

        panel = tk.Frame(self.tab_wallet, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        panel.pack(fill="x", pady=(4, 10))
        self.one_total_label = tk.Label(panel, text="$0.00", font=self.font(30, "bold"), bg=PANEL, fg=ACCENT)
        self.one_total_label.pack(anchor="w", padx=20, pady=(16, 2))
        tk.Label(
            panel,
            text="The house's money: store-read net plus owner-entered cash, counted once, counted right.",
            font=self.font(12), bg=PANEL, fg=MUTED,
        ).pack(anchor="w", padx=20)
        self.wallet_figures: dict[str, tk.Label] = {}
        figures = tk.Frame(panel, bg=PANEL)
        figures.pack(fill="x", padx=20, pady=(10, 16))
        for key, title in (
            ("sales", "Sales"), ("donations", "Donations"), ("fees", "Fees kept"),
            ("net", "Net"), ("pending_payouts", "Pending payouts"), ("cash_total", "Owner-entered cash"),
        ):
            cell = tk.Frame(figures, bg=PANEL)
            cell.pack(side="left", padx=(0, 26))
            tk.Label(cell, text=title, font=self.font(12, "bold"), bg=PANEL, fg=MUTED).pack(anchor="w")
            value = tk.Label(cell, text="$0.00", font=self.font(20, "bold"), bg=PANEL, fg=INK)
            value.pack(anchor="w")
            self.wallet_figures[key] = value

        self.pending_note_var = tk.StringVar(value="Pending payouts: nothing read yet.")
        tk.Label(
            panel, textvariable=self.pending_note_var, font=self.font(11), bg=PANEL, fg=MUTED,
            anchor="w", justify="left", wraplength=1020,
        ).pack(anchor="w", padx=20, pady=(0, 12))

        self.wallet_tree = self._make_tree(
            self.tab_wallet, ("store", "sales", "donations", "fees", "net", "pending"),
            ("Store", "Sales", "Donations", "Fees", "Net", "Pending payouts"), height=6,
        )
        tk.Label(
            self.tab_wallet, text="Owner-entered cash positions (by hand, in their own labeled rows)",
            font=self.font(14, "bold"), bg=BG, fg=INK,
        ).pack(anchor="w", pady=(12, 4))
        self.cash_tree = self._make_tree(
            self.tab_wallet, ("label", "amount", "read_at"),
            ("Where", "Amount", "Entered"), height=4,
        )

    def _refresh_wallet(self) -> None:
        data = wallet.totals(self.book, self.period_var.get(), stores_reg=self.stores)
        self.one_total_label.config(text=f"${data['one_total']:.2f}")
        for key in ("sales", "donations", "fees", "net", "pending_payouts", "cash_total"):
            self.wallet_figures[key].config(text=f"${data[key]:.2f}")
        for tree in (self.wallet_tree, self.cash_tree):
            for item in tree.get_children():
                tree.delete(item)
        for line in data["lines"]:
            self.wallet_tree.insert("", "end", values=(
                line["store"], f"${line['sales']:.2f}", f"${line['donations']:.2f}",
                f"${line['fees']:.2f}", f"${line['net']:.2f}", f"${line.get('pending', 0.0):.2f}",
            ))
        for row in data["cash"]:
            self.cash_tree.insert("", "end", values=(row["label"], f"${row['amount']:.2f}", row["read_at"]))
        pending_rows = data.get("pending_rows", [])
        if pending_rows:
            self.pending_note_var.set("Pending payouts as last read: " + " · ".join(
                f"{row['store']} ${row['pending']:.2f} [{row['source']} · read {row['read_at']}] — gate: {row['gate']}"
                for row in pending_rows
            ))
        else:
            self.pending_note_var.set("Pending payouts: nothing read yet.")

    # -- the stores tab (the Ledger) -------------------------------------

    def _build_stores_tab(self) -> None:
        top = tk.Frame(self.tab_stores, bg=BG)
        top.pack(fill="x", pady=(12, 6))
        tk.Label(top, text="The Stores", font=self.font(20, "bold"), bg=BG, fg=INK).pack(side="left")
        for text, command in (
            ("Add Store…", self._add_store_dialog),
            ("Set Health…", self._set_health_dialog),
            ("Record Sale or Donation…", self._record_dialog),
            ("Add Cash Position…", self._cash_dialog),
        ):
            tk.Button(
                top, text=text, font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(side="left", padx=(8, 0))

        row2 = tk.Frame(self.tab_stores, bg=BG)
        row2.pack(fill="x", pady=(0, 4))
        for text, command in (
            ("Check Key in Vault", self._check_key),
            ("Read Gumroad", self._read_gumroad),
            ("Gumroad Reading…", self._show_gumroad_reading),
            ("Read eBay", self._read_ebay),
            ("eBay Reading…", self._show_ebay_reading),
            ("Watch…", self._watch_dialog),
        ):
            tk.Button(
                row2, text=text, font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(side="left", padx=(8, 0))
        self.watch_var = tk.StringVar(value="The Watch — the schedule is read when the book turns ON.")
        tk.Label(
            self.tab_stores, textvariable=self.watch_var, font=self.font(11), bg=BG, fg=MUTED,
            anchor="w", justify="left", wraplength=1020,
        ).pack(fill="x", pady=(2, 2))

        self.stores_tree = self._make_tree(
            self.tab_stores, ("store", "flag", "note", "source", "read_at"),
            ("Store", "Health", "In plain words", "Source", "Read at"), height=4,
        )
        tk.Label(
            self.tab_stores, text="The Ledger — every record with its source and the time it was read",
            font=self.font(14, "bold"), bg=BG, fg=INK,
        ).pack(anchor="w", pady=(14, 4))
        self.records_tree = self._make_tree(
            self.tab_stores,
            ("read_at", "store", "kind", "item", "amount", "fees", "net", "source"),
            ("Read at", "Store", "Kind", "Item", "Amount", "Fees", "Net", "Source"), height=7,
        )

    def _refresh_stores(self) -> None:
        for item in self.stores_tree.get_children():
            self.stores_tree.delete(item)
        for row in self.stores.rows():
            self.stores_tree.insert("", "end", values=(
                row["name"], row["flag"], row["health_note"], row["source"], row["read_at"] or "NOT READ",
            ))
        for item in self.records_tree.get_children():
            self.records_tree.delete(item)
        for record in self.book.records():
            self.records_tree.insert("", "end", values=(
                record["read_at"], record["store"], record["kind"], record["item"],
                f"${record['amount']:.2f}", f"${record['fees']:.2f}", f"${record['net']:.2f}",
                record["source"],
            ))

    def _form_dialog(self, title: str, intro: str, fields, on_submit) -> None:
        """A small honest dialog: one labeled field per row, then a Save button."""
        if not self.is_on:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("THE LEDGER HANDSHAKE — " + title)
        dialog.configure(bg=PANEL)
        dialog.transient(self.root)
        dialog.geometry("620x430")
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        tk.Label(dialog, text=title, font=self.font(20, "bold"), bg=PANEL, fg=INK).pack(anchor="w", padx=20, pady=(16, 4))
        tk.Label(
            dialog, text=intro, font=self.font(13), bg=PANEL, fg=MUTED, justify="left", wraplength=560,
        ).pack(anchor="w", padx=20, pady=(0, 10))
        holders: dict[str, tk.StringVar] = {}
        box = tk.Frame(dialog, bg=PANEL)
        box.pack(fill="both", expand=True, padx=20)
        for key, label, default, options in fields:
            tk.Label(box, text=label, font=self.font(14, "bold"), bg=PANEL, fg=INK).pack(anchor="w", pady=(6, 2))
            var = tk.StringVar(value=default)
            if options == "password":
                tk.Entry(box, textvariable=var, show="\u2022", font=self.font(15), bg="#ffffff", fg=INK, width=44).pack(anchor="w")
            elif options:
                ttk.Combobox(
                    box, textvariable=var, values=list(options), state="readonly", font=self.font(14),
                ).pack(anchor="w")
            else:
                tk.Entry(box, textvariable=var, font=self.font(15), bg="#ffffff", fg=INK, width=44).pack(anchor="w")
            holders[key] = var

        def submit() -> None:
            values = {key: var.get() for key, var in holders.items()}
            try:
                on_submit(values)
            except (backup.BackupError, book.BookError, stores.StoreError, ValueError, KeyError) as exc:
                self.sound("error")
                messagebox.showerror("THE LEDGER HANDSHAKE", str(exc), parent=dialog)
                return
            dialog.destroy()

        buttons = tk.Frame(dialog, bg=PANEL)
        buttons.pack(side="bottom", anchor="e", padx=20, pady=(8, 16))
        tk.Button(
            buttons, text="Save", font=self.font(15, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=16, pady=8,
            relief="raised", bd=3, cursor="hand2", command=submit,
        ).pack(side="left")
        tk.Button(
            buttons, text="Cancel", font=self.font(14, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=12, pady=8, relief="raised", bd=2,
            cursor="hand2", command=dialog.destroy,
        ).pack(side="left", padx=(10, 0))

    def _add_store_dialog(self) -> None:
        def done(values):
            self.stores.add(values["name"])
            self._refresh_all()
            self.sound("ok")
            self._say(f"Added {values['name']}. Its health says NOT READ until it is read.")
        self._form_dialog(
            "Add a store",
            "Put any store you sell on into the watch. Its health says NOT READ until it is read.",
            [("name", "Store name (e.g. Gumroad, eBay)", "", None)],
            done,
        )

    def _set_health_dialog(self) -> None:
        names = self.stores.names()
        if not names:
            self.sound("tap")
            self._say("Add a store first, then set its health.")
            return

        def done(values):
            can_sell = values["health"] == stores.CAN_SELL
            self.stores.set_health(values["store"], can_sell, values["note"], stores.OWNER_ENTERED)
            self._refresh_all()
            self.sound("ok")
            self._say(f"{values['store']}: {stores.flag_of(self.stores.get(values['store']))}.")
        self._form_dialog(
            "Set a store's health",
            "A store that cannot take money is flagged CANNOT SELL, never silently counted.",
            [
                ("store", "Store", names[0], names),
                ("health", "Can it sell right now?", stores.CAN_SELL, [stores.CAN_SELL, stores.CANNOT_SELL]),
                ("note", "In plain words — why", "", None),
            ],
            done,
        )

    def _record_dialog(self) -> None:
        known = list(dict.fromkeys(self.stores.names() + self.book.stores()))

        def done(values):
            kind = "donation" if values["kind"] == "Donation" else "sale"
            record = self.book.record(values["store"], values["item"], values["amount"], values["fees"], kind=kind)
            book.save_book(self.book, self.book_path)
            if kind == "sale":
                first = sum(1 for item in self.book.records() if item["kind"] == "sale") == 1
                alert = self.bell.sale(record["store"], record["item"], record["amount"], first)
                self._log_alert(alert["kind"], record["store"], alert["message"], record["source"])
                self._say(alert["message"])
            else:
                self._say(
                    f"Recorded donation on {record['store']}: ${record['amount']:.2f} "
                    f"(source {record['source']}, read {record['read_at']})."
                )
            self._refresh_all()
            self.sound("ok")

        self._form_dialog(
            "Record a sale or a donation",
            "Sales and donations are kept in separate columns, always. What is entered by hand is labeled OWNER-ENTERED with the time.",
            [
                ("store", "Store", known[0] if known else "", known or None),
                ("kind", "Kind", "Sale", ["Sale", "Donation"]),
                ("item", "Item", "", None),
                ("amount", "Amount in dollars", "0.00", None),
                ("fees", "Fees kept by the store", "0.00", None),
            ],
            done,
        )

    def _cash_dialog(self) -> None:
        def done(values):
            row = self.book.cash_position(values["label"], values["amount"])
            book.save_book(self.book, self.book_path)
            self._refresh_all()
            self.sound("ok")
            self._say(f"Cash position {row['label']} ${row['amount']:.2f} entered by hand at {row['read_at']} (OWNER-ENTERED).")
        self._form_dialog(
            "Add an owner-entered cash position",
            "Cash App, PayPal, bank — money the owner counts by hand. It sits in its own labeled row, never mixed with store-read figures.",
            [("label", "Where (Cash App, PayPal, bank…)", "", None), ("amount", "Amount in dollars", "0.00", None)],
            done,
        )

    def _check_key(self) -> None:
        chosen = self.stores_tree.selection()
        if not chosen:
            self.sound("tap")
            self._say("Pick a store in the list first, then check its key in the vault.")
            return
        name = self.stores_tree.item(chosen[0], "values")[0]
        try:
            handshake_bridge.key_for(self.vault, name)
        except handshake_bridge.KeyUnavailable as exc:
            self.sound("error")
            self._say(str(exc))
            messagebox.showinfo("THE LEDGER HANDSHAKE", str(exc))
            return
        self.sound("ok")
        self._say(f"The vault handed over the key for {name} — used for this one check, and kept nothing.")

    def _read_store(self, name: str, reader):
        """Read one store through the open vault's key. Returns (result, error text)."""
        try:
            return reader.refresh(self.vault, self.stores, self.book), None
        except handshake_bridge.KeyUnavailable as exc:
            return None, str(exc)
        except stores.RateLimited as exc:
            return None, str(exc)

    def _ring_sales(self, name: str, result) -> None:
        prior_sales = sum(1 for item in self.book.records() if item["store"] == name and item["kind"] == "sale")
        for sale in result.get("new_sales", []):
            first = prior_sales == 0
            prior_sales += 1
            alert = self.bell.sale(name, sale["item"], sale["amount"], first)
            self._log_alert(alert["kind"], name, alert["message"], result["reading"].get("source", ""))

    def _read_one(self, name: str, reader) -> None:
        result, error = self._read_store(name, reader)
        if error is not None:
            self.sound("error")
            self._say(error)
            token_word = "access token" if name == "Gumroad" else "OAuth token"
            messagebox.showinfo(
                "THE LEDGER HANDSHAKE",
                f"{error}\n\nAdd a {name} entry in the Vault tab with the {token_word} as its password.",
            )
            return
        self._ring_sales(name, result)
        for alert in self.watch.observe(name, result["reading"]):
            self.bell.alert(alert["kind"], alert["message"])
            self._log_alert(alert["kind"], name, alert["message"], result["reading"].get("source", ""))
        book.save_book(self.book, self.book_path)
        self._refresh_all()
        self.sound("ok")
        self._say(f"{name} read at {result['reading']['read_at']} — {result['recorded']} new sale(s) recorded.")
        self._show_reading(name, reader, result["reading"], result["recorded"])

    def _read_gumroad(self) -> None:
        self._read_one("Gumroad", gumroad)

    def _read_ebay(self) -> None:
        self._read_one("eBay", ebay)

    def _show_store_reading(self, name: str, reader) -> None:
        store = self.stores.get(name)
        reading = store.get("reading") if store else None
        if not isinstance(reading, dict) or not reading.get("figures"):
            self.sound("tap")
            self._say(f"Nothing has been read from {name} yet — press Read {name}.")
            return
        self._show_reading(name, reader, {
            "store": name,
            "source": reading.get("source", stores.NOT_READ),
            "read_at": reading.get("read_at", stores.NOT_READ),
            "figures": reading.get("figures", {}),
            "notes": reading.get("notes", []),
            "health": store.get("can_sell"),
            "health_note": store.get("health_note", stores.NOT_READ),
        }, None)

    def _show_gumroad_reading(self) -> None:
        self._show_store_reading("Gumroad", gumroad)

    def _show_ebay_reading(self) -> None:
        self._show_store_reading("eBay", ebay)

    def _show_reading(self, name: str, reader, reading: dict, recorded) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title(f"THE LEDGER HANDSHAKE — {name} reading")
        dialog.configure(bg=PANEL)
        dialog.transient(self.root)
        dialog.geometry("820x500")
        tk.Label(dialog, text=f"{name} — the reading", font=self.font(20, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=20, pady=(16, 4)
        )
        lines = reader.reading_lines(reading)
        if recorded is not None:
            lines.append(f"New sales recorded in the Ledger: {recorded}.")
        text = tk.Text(dialog, font=("Courier", 12), bg="#ffffff", fg=INK, wrap="word", relief="flat")
        text.pack(fill="both", expand=True, padx=20, pady=(4, 10))
        text.insert("1.0", "\n".join(lines))
        text.config(state="disabled")
        tk.Button(
            dialog, text="Close", font=self.font(15, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=14, pady=8, relief="raised", bd=2,
            cursor="hand2", command=dialog.destroy,
        ).pack(anchor="e", padx=20, pady=(0, 14))

    # -- the Watch -------------------------------------------------------

    def _on_open_read(self) -> None:
        if self.is_on:
            self._read_all_stores("the full read on opening")
        self._refresh_watch_label()

    def _watch_tick(self) -> None:
        if self.is_on and self.watch.due():
            self.watch.mark_swept()
            self._refresh_watch_label()
            self._read_all_stores("the sweep")
        self.root.after(30000, self._watch_tick)

    def _read_all_stores(self, reason: str) -> None:
        if not self.vault.is_open:
            self._say("No store can be read while the vault is sealed — open it on the Vault tab for the keys.")
            return
        if not any(handshake_bridge.has_key(self.vault, name) for name, _ in self.READERS):
            self._say(f"No Gumroad or eBay key stands in the vault yet for {reason} — add one on the Vault tab.")
            return
        for name, reader in self.READERS:
            if not handshake_bridge.has_key(self.vault, name):
                continue
            result, error = self._read_store(name, reader)
            if error is not None:
                self._say(f"{name}: {error}")
                continue
            self._ring_sales(name, result)
            for alert in self.watch.observe(name, result["reading"]):
                self.bell.alert(alert["kind"], alert["message"])
                self._log_alert(alert["kind"], name, alert["message"], result["reading"].get("source", ""))
        book.save_book(self.book, self.book_path)
        self._refresh_all()
        self.sound("ok")
        self._say(f"{reason[:1].upper()}{reason[1:]} done — every figure carries its source and the time it was read.")

    def _watch_dialog(self) -> None:
        def done(values):
            self.watch.set_sweep_at(values["sweep_at"])
            self.watch.set_dark_after_hours(values["dark_after"])
            self._refresh_watch_label()
            self.sound("ok")
            self._say(
                f"The Watch: sweep at {self.watch.sweep_at} daily, a store dark after {self.watch.dark_after_hours} hour(s)."
            )
        self._form_dialog(
            "The Watch",
            "The house's morning check: a sweep on the schedule you set (08:46 by default), a full read whenever the book opens, and a report only when something moved.",
            [
                ("sweep_at", "Sweep time each day (HH:MM)", self.watch.sweep_at, None),
                ("dark_after", "A store gone dark after (hours without readable data)", str(self.watch.dark_after_hours), None),
            ],
            done,
        )

    def _refresh_watch_label(self) -> None:
        if not hasattr(self, "watch_var"):
            return
        last = self.watch.last_sweep or "never"
        self.watch_var.set(
            f"The Watch — sweep at {self.watch.sweep_at} daily · store dark after {self.watch.dark_after_hours} hour(s) "
            f"· last sweep: {last} · report on change only"
        )

    # -- the Alerts log --------------------------------------------------

    def _log_alert(self, kind: str, store: str, message: str, source: str = "") -> None:
        try:
            self.alert_log.add(kind, store, message, source)
        except ValueError:
            return
        self._refresh_alerts()

    def _build_alerts_tab(self) -> None:
        top = tk.Frame(self.tab_alerts, bg=BG)
        top.pack(fill="x", pady=(12, 6))
        tk.Label(top, text="The Alerts", font=self.font(20, "bold"), bg=BG, fg=INK).pack(side="left")
        for text, command in (
            ("Mark Read", self._mark_alert_read),
            ("Mark All Read", self._mark_all_alerts_read),
            ("Clear Log", self._clear_alerts),
        ):
            tk.Button(
                top, text=text, font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(side="right", padx=(8, 0))
        self.alerts_list = tk.Listbox(
            self.tab_alerts, font=self.font(13), bg=PANEL, fg=INK, selectbackground=ACCENT,
            selectforeground="#ffffff", activestyle="none", height=18, relief="flat",
            highlightbackground=LINE, highlightthickness=2,
        )
        self.alerts_list.pack(fill="both", expand=True, pady=(4, 6))

    def _refresh_alerts(self) -> None:
        if not hasattr(self, "alerts_list"):
            return
        self.alerts_list.delete(0, "end")
        rows = self.alert_log.rows()
        for alert in rows:
            mark = "*" if not alert["read"] else " "
            source = f" · {alert['source']}" if alert["source"] else ""
            self.alerts_list.insert(
                "end",
                f"{mark} [{alert['kind'].upper()}] {alert['store']} — {alert['message']} ({alert['at']}{source})",
            )
        if not rows:
            self.alerts_list.insert("end", "Nothing has moved since the last sweep.")
        unread = self.alert_log.unread()
        self.notebook.tab(self.tab_alerts, text=f"Alerts ({unread})" if unread else "Alerts")

    def _mark_alert_read(self) -> None:
        selection = self.alerts_list.curselection()
        if not selection:
            self.sound("tap")
            self._say("Pick an alert in the list first, then press Mark Read.")
            return
        rows = self.alert_log.rows()
        if selection[0] < len(rows):
            self.alert_log.mark_read(rows[selection[0]]["id"])
        self._refresh_alerts()
        self.sound("ok")
        self._say("Alert marked read.")

    def _mark_all_alerts_read(self) -> None:
        self.alert_log.mark_all_read()
        self._refresh_alerts()
        self.sound("ok")
        self._say("Every alert marked read.")

    def _clear_alerts(self) -> None:
        self.alert_log.clear()
        self._refresh_alerts()
        self.sound("ok")
        self._say("The alert log is cleared.")

    # -- the code discipline, the assistant, the statement and the backup

    def _show_code_road(self, entry: dict) -> None:
        site = str(entry.get("site", "")).strip()
        if not site:
            self.code_var.set("This key has no site — no code road to show.")
            return
        count = self.codes.count_for(site)
        limit = self.codes.limit_for(site)
        line = (
            f"{codes.road_for(entry)} · code requests today: {count} of {limit} "
            f"({max(0, limit - count)} left)"
        )
        warning = self.codes.warning_for(site)
        if warning:
            line += f" · {warning}"
        self.code_var.set(line)

    def _record_code_request(self) -> None:
        if not self.vault.is_open:
            return
        if self.selected_index is None or self.selected_index >= len(self.vault.entries):
            self.sound("tap")
            self._say("Select a key in the list first, then record the code request.")
            return
        entry = self.vault.entries[self.selected_index]
        site = str(entry.get("site", "")).strip()
        if not site:
            self.sound("error")
            self._say("That key has no site to count a code request against.")
            return
        warning = self.codes.warning_for(site)
        if warning and not messagebox.askyesno(
            "THE LEDGER HANDSHAKE", warning + "\n\nRecord the request anyway?"
        ):
            self.sound("tap")
            return
        row = self.codes.record_request(site)
        self._show_code_road(entry)
        self.sound("ok")
        tail = "limit tripped" if row["tripped"] else f"{row['left']} left"
        self._say(
            f"Code request recorded for {site}: {row['count']} of {row['limit']} today, {tail}. "
            f"Road: {codes.road_for(entry)}"
        )

    def _open_assistant(self) -> None:
        if not self.is_on:
            self.sound("tap")
            self._say("Turn the book ON first, then open the Setup Assistant.")
            return
        setup_assistant.SetupAssistant(self)

    def show_health_tab(self) -> None:
        self.notebook.select(self.tab_health)

    def _export_statement(self) -> None:
        try:
            text = statement.build(self.book, self.stores, self.period_var.get())
        except ValueError as exc:
            self.sound("error")
            self._say(str(exc))
            return
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), statement.filename())
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        self.sound("ok")
        self._say(f"Statement written: {os.path.basename(path)} — no password and no key inside.")
        messagebox.showinfo(
            "THE LEDGER HANDSHAKE",
            f"Statement written for the period: {self.period_var.get()}.\n\n{path}\n\n"
            "No password and no key is written in it.",
        )

    def _house_paths(self) -> dict:
        here = os.path.dirname(os.path.abspath(__file__))
        return {
            "vault": self.vault.path,
            "book": self.book_path or os.path.join(here, "ledger.book.json"),
            "stores": self.stores.path,
            "watch": self.watch.path,
            "health": self.health.path,
            "alerts": self.alert_log.path,
        }

    def _backup_dialog(self) -> None:
        if not self.vault.is_open:
            self.sound("tap")
            self._say("Open the vault first — the backup is sealed with the vault's master password.")
            return

        def done(values):
            path = backup.default_backup_path()
            parts = backup.gather(self._house_paths())
            backup.write_backup(path, values["password"], parts)
            self.sound("ok")
            self._say(f"Backup written: {backup.BACKUP_NAME} — sealed with the master password, no key inside.")

        self._form_dialog(
            "Back up the whole house",
            "One file holds the vault, the ledger book, the stores with their last readings, the Watch settings, "
            "the health marks and the alert log — sealed with the master password. Keep that password: the file "
            "does not open without it.",
            [("password", "Master password", "", "password")],
            done,
        )

    def _restore_dialog(self) -> None:
        if not self.is_on:
            self.sound("tap")
            return
        path = filedialog.askopenfilename(
            title="THE LEDGER HANDSHAKE — open a backup",
            initialdir=os.path.dirname(backup.default_backup_path()),
            filetypes=[("Ledger Handshake backup", "*.handshake"), ("All files", "*.*")],
        )
        if not path:
            self.sound("tap")
            return
        paths = self._house_paths()

        def done(values):
            summary = backup.restore(path, values["password"], paths)
            self.vault = vault.Vault(paths["vault"])
            self.verifier = verifier.Verifier(self.vault)
            try:
                self.vault.open(values["password"])
            except vault.VaultError:
                self.vault.seal()
            try:
                self.book = book.load_book(paths["book"])
            except book.BookError:
                self.book = book.Book()
            self.stores = stores.Stores(paths["stores"])
            self.watch = watch.Watch(paths["watch"])
            self.health = health.Health(paths["health"])
            self.alert_log = alerts.Alerts(paths["alerts"])
            self.selected_index = None
            self._refresh_all()
            self.sound("ok")
            self._say(
                f"Backup restored: {summary['written']} file(s), {summary['records']} ledger record(s), "
                f"{summary['stores']} store(s), {summary['alerts']} alert(s)."
            )

        self._form_dialog(
            "Restore a backup",
            "Enter the master password the backup was sealed with. A file that does not open under it "
            "changes nothing on this device.",
            [("password", "Master password", "", "password")],
            done,
        )

    # -- the vault tab (the Handshake) -----------------------------------

    def _build_vault_tab(self) -> None:
        holder = tk.Frame(self.tab_vault, bg=BG)
        holder.pack(fill="both", expand=True)

        road_row = tk.Frame(holder, bg=BG)
        road_row.pack(fill="x", pady=(8, 2))
        for text, command in (
            ("Setup Assistant…", self._open_assistant),
            ("Back Up the House…", self._backup_dialog),
            ("Restore a Backup…", self._restore_dialog),
        ):
            tk.Button(
                road_row, text=text, font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(side="left", padx=(0, 8))

        self.locked_frame = tk.Frame(holder, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        self.locked_title = tk.Label(self.locked_frame, text="The vault is sealed", font=self.font(22, "bold"), bg=PANEL, fg=INK)
        self.locked_title.pack(anchor="w", padx=26, pady=(24, 6))
        self.locked_text = tk.Label(
            self.locked_frame,
            text="The Ledger holds no passwords of its own — it asks the open vault for the key it needs and keeps nothing.",
            font=self.font(14), bg=PANEL, fg=MUTED, justify="left", wraplength=820,
        )
        self.locked_text.pack(anchor="w", padx=26, pady=(0, 14))
        tk.Label(self.locked_frame, text="Master password", font=self.font(15, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=26
        )
        self.master_var = tk.StringVar()
        self.master_entry = tk.Entry(
            self.locked_frame, textvariable=self.master_var, show="\u2022", font=self.font(18),
            width=34, bg="#ffffff", fg=INK, relief="solid", bd=2,
        )
        self.master_entry.pack(anchor="w", padx=26, pady=(4, 10))
        self.confirm_var = tk.StringVar()
        self.confirm_entry = tk.Entry(
            self.locked_frame, textvariable=self.confirm_var, show="\u2022", font=self.font(18),
            width=34, bg="#ffffff", fg=INK, relief="solid", bd=2,
        )
        self.locked_btn = tk.Button(
            self.locked_frame, text="Open the Vault", font=self.font(17, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=20, pady=10,
            relief="raised", bd=3, cursor="hand2", command=self._locked_action,
        )
        self.locked_btn.pack(anchor="w", padx=26, pady=(4, 24))
        self.master_entry.bind("<Return>", lambda event: self._locked_action())
        self.confirm_entry.bind("<Return>", lambda event: self._locked_action())

        self.gate_frame = tk.Frame(holder, bg=PANEL, highlightbackground=LINE, highlightthickness=2)

        self.vault_open_frame = tk.Frame(holder, bg=BG)
        left = tk.Frame(self.vault_open_frame, bg=BG)
        left.pack(side="left", fill="both", padx=(0, 10))
        tk.Label(left, text="Keys in the vault", font=self.font(15, "bold"), bg=BG, fg=INK).pack(anchor="w")
        self.entry_list = tk.Listbox(
            left, font=self.font(14), bg=PANEL, fg=INK, selectbackground=ACCENT, selectforeground="#ffffff",
            activestyle="none", width=28, height=8, exportselection=False, relief="flat",
            highlightbackground=LINE, highlightthickness=2,
        )
        self.entry_list.pack(fill="both", expand=True)
        self.entry_list.bind("<<ListboxSelect>>", self._on_pick_entry)
        for text, command in (
            ("New Entry", self.new_entry),
            ("Delete Entry", self.delete_entry),
            ("Copy Password", self.copy_password),
            ("Second Gate…", self._gate_dialog),
            ("Mark Key Rejected", self.mark_rejected),
            ("Key Works Again", self.clear_rejected),
            ("Record Code Request", self._record_code_request),
        ):
            tk.Button(
                left, text=text, font=self.font(13, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(fill="x", pady=(6 if text == "New Entry" else 3, 0))
        self.code_var = tk.StringVar(value="Select a key to see its code road.")
        tk.Label(
            left, textvariable=self.code_var, font=self.font(11), bg=BG, fg=MUTED,
            justify="left", wraplength=230, anchor="w",
        ).pack(fill="x", pady=(8, 0))

        form = tk.Frame(self.vault_open_frame, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
        form.pack(side="left", fill="both", expand=True)
        form.grid_columnconfigure(1, weight=1)
        row = 0
        for key, label in (
            ("site", "Site"), ("username", "Username"), ("password", "Password"),
            ("email", "Email the account hangs on"), ("linked_accounts", "Linked accounts"),
            ("last_verified", "Last verified (YYYY-MM-DD)"),
        ):
            tk.Label(form, text=label, font=self.font(13, "bold"), bg=PANEL, fg=INK, anchor="w").grid(
                row=row, column=0, sticky="w", padx=(12, 8), pady=(8, 2)
            )
            var = tk.StringVar()
            tk.Entry(
                form, textvariable=var, font=self.font(14), bg="#ffffff", fg=INK,
                show="\u2022" if key == "password" else "",
            ).grid(row=row, column=1, sticky="ew", padx=(0, 12), pady=(8, 2))
            self.form_vars[key] = var
            row += 1
        tk.Label(form, text="How it signs in", font=self.font(13, "bold"), bg=PANEL, fg=INK, anchor="w").grid(
            row=row, column=0, sticky="w", padx=(12, 8), pady=(8, 2)
        )
        self.sign_in_var = tk.StringVar(value=vault.SIGN_IN_OPTIONS[0])
        ttk.Combobox(
            form, textvariable=self.sign_in_var, values=vault.SIGN_IN_OPTIONS, state="readonly", font=self.font(14),
        ).grid(row=row, column=1, sticky="w", padx=(0, 12), pady=(8, 2))
        row += 1
        tk.Label(form, text="Notes", font=self.font(13, "bold"), bg=PANEL, fg=INK, anchor="w").grid(
            row=row, column=0, sticky="nw", padx=(12, 8), pady=(8, 2)
        )
        self.notes_text = tk.Text(
            form, font=self.font(14), bg="#ffffff", fg=INK, height=3, wrap="word",
            relief="solid", bd=1, highlightthickness=0,
        )
        self.notes_text.grid(row=row, column=1, sticky="nsew", padx=(0, 12), pady=(8, 2))
        row += 1
        tk.Button(
            form, text="Save Entry", font=self.font(16, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=18, pady=8,
            relief="raised", bd=3, cursor="hand2", command=self.save_entry,
        ).grid(row=row, column=1, sticky="e", padx=(0, 12), pady=(8, 12))

    def _refresh_vault(self) -> None:
        self.locked_frame.pack_forget()
        self.gate_frame.pack_forget()
        self.vault_open_frame.pack_forget()
        if self.vault.is_open:
            self.vault_open_frame.pack(fill="both", expand=True)
            self._refresh_entries()
            return
        if self.verifier.awaiting_gate:
            self.gate_frame.pack(fill="both", expand=True)
            return
        self.locked_frame.pack(fill="both", expand=True)
        first_run = not self.vault.exists
        self.locked_title.config(text="First run — make your vault" if first_run else "The vault is sealed")
        self.locked_text.config(text=(
            "Choose one master password. It is never stored anywhere — it is the only key to the vault. "
            "Write it down and keep it in your house."
            if first_run else
            "The Ledger holds no passwords of its own — it asks the open vault for the key it needs and keeps "
            "nothing. Turn it ON with your master password. A wrong password leaves the file shut."
        ))
        self.locked_btn.config(text="Create the Vault" if first_run else "Open the Vault")
        if first_run:
            self.confirm_entry.pack(anchor="w", padx=26, pady=(0, 10), before=self.locked_btn)
        else:
            self.confirm_entry.pack_forget()

    def _locked_action(self) -> None:
        password = self.master_var.get()
        if self.vault.exists:
            if not password:
                self._say("Enter your master password to open the vault.")
                self.sound("error")
                return
            try:
                challenge = self.verifier.begin(password)
            except vault.WrongMasterPassword:
                self.master_var.set("")
                self.sound("error")
                self._say("Wrong master password — the vault did not open.")
                return
            except vault.VaultError as exc:
                self.sound("error")
                self._say(str(exc))
                return
            self.master_var.set("")
            if challenge is not None:
                self.sound("tap")
                self._say("The master password was right. The second gate stands before the vault.")
                self._show_gate(challenge)
                return
            self.sound("ok")
            self._say("Vault open. The Ledger asks it for a key and keeps nothing.")
            self._refresh_all()
            return
        confirm = self.confirm_var.get()
        if not password:
            self._say("Choose a master password first.")
            self.sound("error")
            return
        if password != confirm:
            self.confirm_var.set("")
            self.sound("error")
            self._say("The two master passwords do not match.")
            return
        try:
            self.vault.create(password)
        except vault.VaultError as exc:
            self.sound("error")
            self._say(str(exc))
            return
        self.master_var.set("")
        self.confirm_var.set("")
        self.sound("ok")
        self._say("Vault created, encrypted on this device. The Handshake keeps the keys.")
        self._refresh_all()

    def _show_gate(self, challenge: dict) -> None:
        for child in self.gate_frame.winfo_children():
            child.destroy()
        self.gate_vars = []
        self.gate_kind = challenge.get("type")
        tk.Label(self.gate_frame, text="The second gate", font=self.font(22, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=26, pady=(24, 4)
        )
        tk.Label(
            self.gate_frame, text="The master password was right. Answer the second gate to open the vault.",
            font=self.font(14), bg=PANEL, fg=MUTED,
        ).pack(anchor="w", padx=26, pady=(0, 12))
        form = tk.Frame(self.gate_frame, bg=PANEL)
        form.pack(fill="x", padx=26)
        if self.gate_kind == "security":
            for question in challenge.get("questions", []):
                tk.Label(
                    form, text=question, font=self.font(15, "bold"), bg=PANEL, fg=INK,
                    justify="left", wraplength=780,
                ).pack(anchor="w", pady=(0, 2))
                var = tk.StringVar()
                tk.Entry(form, textvariable=var, font=self.font(16), width=38, bg="#ffffff", fg=INK,
                         relief="solid", bd=2).pack(anchor="w", pady=(0, 10))
                self.gate_vars.append(var)
        else:
            prompt = "One-time code" if self.gate_kind == "codes" else "Local confirm code"
            tk.Label(form, text=prompt, font=self.font(15, "bold"), bg=PANEL, fg=INK).pack(anchor="w")
            var = tk.StringVar()
            tk.Entry(form, textvariable=var, show="\u2022", font=self.font(18), width=34, bg="#ffffff", fg=INK,
                     relief="solid", bd=2).pack(anchor="w", pady=(4, 10))
            self.gate_vars.append(var)
        buttons = tk.Frame(self.gate_frame, bg=PANEL)
        buttons.pack(anchor="w", padx=26, pady=(8, 24))
        tk.Button(
            buttons, text="Answer the Gate", font=self.font(17, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=20, pady=10,
            relief="raised", bd=3, cursor="hand2", command=self._gate_action,
        ).pack(side="left")
        tk.Button(
            buttons, text="Start Over", font=self.font(14, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=14, pady=10, relief="raised", bd=2,
            cursor="hand2", command=self._gate_start_over,
        ).pack(side="left", padx=(10, 0))
        self._refresh_vault()

    def _gate_action(self) -> None:
        if not self.verifier.awaiting_gate or not self.gate_vars:
            self._refresh_vault()
            return
        if self.gate_kind == "security":
            answer = [var.get() for var in self.gate_vars]
        else:
            answer = self.gate_vars[0].get()
        try:
            opened = self.verifier.verify(answer)
        except verifier.VerifierError as exc:
            self.sound("error")
            self._say(str(exc))
            return
        if not opened:
            for var in self.gate_vars:
                var.set("")
            self.sound("error")
            self._say("The gate did not open — the answer was refused. The vault stays sealed.")
            return
        self.gate_vars = []
        self.gate_kind = None
        self.sound("ok")
        self._say("Vault open — the second gate answered.")
        self._refresh_all()

    def _gate_start_over(self) -> None:
        self.verifier.cancel()
        self.gate_vars = []
        self.gate_kind = None
        self.sound("tap")
        self._say("The vault stays sealed. Start again with the master password.")
        self._refresh_all()

    # -- vault entries ---------------------------------------------------

    def _refresh_entries(self) -> None:
        self.entry_list.delete(0, "end")
        for entry in self.vault.entries:
            mark = " [STALE]" if self.health.is_rejected(entry.get("site", "")) else ""
            self.entry_list.insert(
                "end",
                f"{entry['site'] or '(no site)'} — {entry['username'] or '(no username)'}{mark}",
            )

    def _on_pick_entry(self, event=None) -> None:
        selection = self.entry_list.curselection()
        if not selection:
            return
        self.selected_index = selection[0]
        entry = self.vault.entries[self.selected_index]
        self._load_form(entry)
        self._show_code_road(entry)
        self.sound("tap")

    def _clear_form(self) -> None:
        for var in self.form_vars.values():
            var.set("")
        self.sign_in_var.set(vault.SIGN_IN_OPTIONS[0])
        self.notes_text.delete("1.0", "end")
        self.entry_list.selection_clear(0, "end")

    def _load_form(self, entry: dict) -> None:
        for key, var in self.form_vars.items():
            var.set(entry.get(key, ""))
        self.sign_in_var.set(entry.get("sign_in", vault.SIGN_IN_OPTIONS[0]))
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", entry.get("notes", ""))

    def _collect_form(self) -> dict:
        data = {key: var.get() for key, var in self.form_vars.items()}
        data["sign_in"] = self.sign_in_var.get()
        data["notes"] = self.notes_text.get("1.0", "end-1c")
        return data

    def new_entry(self) -> None:
        if not self.vault.is_open:
            return
        self.selected_index = None
        self._clear_form()
        self.form_vars["last_verified"].set(vault.today())
        self.sound("tap")
        self._say("New key — fill it in and press Save Entry.")

    def save_entry(self) -> None:
        if not self.vault.is_open:
            return
        data = self._collect_form()
        if not data["site"].strip() and not data["username"].strip():
            self.sound("error")
            self._say("Add at least a site or a username before saving.")
            return
        try:
            if self.selected_index is None:
                self.selected_index = self.vault.add_entry(data)
                self._say(f"Added {data['site'] or data['username']} — saved encrypted on this device.")
            else:
                self.vault.update_entry(self.selected_index, data)
                self._say(f"Saved changes to {data['site'] or data['username']}.")
        except (vault.VaultError, IndexError) as exc:
            self.sound("error")
            self._say(str(exc))
            return
        self._refresh_all()
        self.entry_list.selection_clear(0, "end")
        if self.selected_index is not None and self.selected_index < self.entry_list.size():
            self.entry_list.selection_set(self.selected_index)
        self.sound("ok")

    def delete_entry(self) -> None:
        if not self.vault.is_open:
            return
        if self.selected_index is None or self.selected_index >= len(self.vault.entries):
            self.sound("tap")
            self._say("Select a key in the list first, then press Delete Entry.")
            return
        site = self.vault.entries[self.selected_index]["site"] or "this key"
        if not messagebox.askyesno("THE LEDGER HANDSHAKE", f"Delete {site} from the vault? This cannot be undone."):
            self.sound("tap")
            return
        try:
            self.vault.delete_entry(self.selected_index)
        except (vault.VaultError, IndexError) as exc:
            self.sound("error")
            self._say(str(exc))
            return
        self.selected_index = None
        self._clear_form()
        self._refresh_all()
        self.sound("ok")
        self._say(f"Deleted {site}. The vault was rewritten encrypted.")

    def copy_password(self) -> None:
        password = self.form_vars["password"].get()
        if not password:
            self.sound("tap")
            self._say("No password in the form to copy.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(password)
            self.root.update()
        except tk.TclError:
            self.sound("error")
            self._say("The clipboard could not be reached.")
            return
        self.sound("ok")
        self._say("Password copied to the clipboard. Clear the clipboard when you are done.")

    def mark_rejected(self) -> None:
        if not self.vault.is_open:
            return
        if self.selected_index is None or self.selected_index >= len(self.vault.entries):
            self.sound("tap")
            self._say("Select a key in the list first, then mark it rejected.")
            return
        site = self.vault.entries[self.selected_index]["site"]
        if not site.strip():
            self.sound("error")
            self._say("That key has no site to mark.")
            return
        self.health.mark_rejected(site)
        self._refresh_all()
        self.sound("ok")
        self._say(f"{site} marked rejected — flagged until the key is replaced.")

    def clear_rejected(self) -> None:
        if not self.vault.is_open:
            return
        if self.selected_index is None or self.selected_index >= len(self.vault.entries):
            self.sound("tap")
            self._say("Select a key in the list first, then clear its stale mark.")
            return
        site = self.vault.entries[self.selected_index]["site"]
        self.health.clear_rejected(site)
        self._refresh_all()
        self.sound("ok")
        self._say(f"{site}: the key works again — stale mark cleared.")

    def _gate_dialog(self) -> None:
        if not self.vault.is_open:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("THE LEDGER HANDSHAKE — Second Gate")
        dialog.configure(bg=PANEL)
        dialog.transient(self.root)
        dialog.geometry("680x430")
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        tk.Label(dialog, text="The second gate", font=self.font(22, "bold"), bg=PANEL, fg=INK).pack(
            anchor="w", padx=20, pady=(16, 2)
        )
        tk.Label(
            dialog,
            text=(
                "After the master password, the Verifier can ask one more proof before the vault opens. "
                f"Right now: {self.verifier.description()}."
            ),
            font=self.font(13), bg=PANEL, fg=MUTED, justify="left", wraplength=620,
        ).pack(anchor="w", padx=20, pady=(0, 8))
        choice = tk.StringVar(value=self.verifier.gate_type() or "none")
        area = tk.Frame(dialog, bg=PANEL)
        fields: dict = {"question": None, "answer": None, "codes": None, "local": None}

        def refresh() -> None:
            for child in area.winfo_children():
                child.destroy()
            kind = choice.get()
            for key in fields:
                fields[key] = None
            if kind == "security":
                fields["question"] = tk.StringVar()
                fields["answer"] = tk.StringVar()
                tk.Label(area, text="Question (shown before the vault opens)", font=self.font(13, "bold"),
                         bg=PANEL, fg=INK).pack(anchor="w")
                tk.Entry(area, textvariable=fields["question"], font=self.font(14), width=56,
                         bg="#ffffff", fg=INK).pack(anchor="w", pady=(0, 6))
                tk.Label(area, text="Answer (stored hashed — enter it again to set the gate)",
                         font=self.font(13, "bold"), bg=PANEL, fg=INK).pack(anchor="w")
                tk.Entry(area, textvariable=fields["answer"], font=self.font(14), width=56,
                         bg="#ffffff", fg=INK).pack(anchor="w")
            elif kind == "codes":
                tk.Label(area, text="One code per line. Each works once. Stored hashed.",
                         font=self.font(13), bg=PANEL, fg=MUTED).pack(anchor="w")
                fields["codes"] = tk.Text(area, font=self.font(14), height=6, bg="#ffffff", fg=INK, wrap="word")
                fields["codes"].pack(fill="both", expand=True)
            elif kind == "local":
                fields["local"] = tk.StringVar()
                tk.Label(area, text="The local confirm code kept on your second device (stored hashed)",
                         font=self.font(13, "bold"), bg=PANEL, fg=INK).pack(anchor="w")
                tk.Entry(area, textvariable=fields["local"], show="\u2022", font=self.font(16), width=32,
                         bg="#ffffff", fg=INK, relief="solid", bd=2).pack(anchor="w")
            else:
                tk.Label(area, text="The master password alone will open the vault.",
                         font=self.font(14), bg=PANEL, fg=MUTED).pack(anchor="w")

        for value, text in (
            ("none", "No second gate — the master password alone"),
            ("security", "Security question"),
            ("codes", "One-time code list"),
            ("local", "Local confirm code for a second device"),
        ):
            tk.Radiobutton(
                dialog, text=text, value=value, variable=choice, font=self.font(14), bg=PANEL, fg=INK,
                activebackground=PANEL, selectcolor=PANEL, anchor="w", command=refresh,
            ).pack(fill="x", padx=20, pady=1)

        def save() -> None:
            kind = choice.get()
            try:
                if kind == "none":
                    self.verifier.remove_gate()
                elif kind == "security":
                    question = fields["question"].get() if fields["question"] is not None else ""
                    answer = fields["answer"].get() if fields["answer"] is not None else ""
                    self.verifier.set_security_questions([(question, answer)])
                elif kind == "codes":
                    lines = fields["codes"].get("1.0", "end-1c").splitlines() if fields["codes"] is not None else []
                    self.verifier.set_one_time_codes(lines)
                else:
                    self.verifier.set_local_code(fields["local"].get() if fields["local"] is not None else "")
            except verifier.VerifierError as exc:
                self.sound("error")
                messagebox.showerror("THE LEDGER HANDSHAKE", str(exc), parent=dialog)
                return
            self.sound("ok")
            self._say(f"Second gate: {self.verifier.description()}.")
            dialog.destroy()

        buttons = tk.Frame(dialog, bg=PANEL)
        buttons.pack(side="bottom", anchor="e", padx=20, pady=(6, 14))
        tk.Button(
            buttons, text="Save the Gate", font=self.font(15, "bold"), bg=ACCENT, fg="#ffffff",
            activebackground="#5e1515", activeforeground="#ffffff", padx=14, pady=8,
            relief="raised", bd=3, cursor="hand2", command=save,
        ).pack(side="left")
        tk.Button(
            buttons, text="Cancel", font=self.font(14, "bold"), bg="#e2dac6", fg=INK,
            activebackground="#d6cdb6", padx=12, pady=8, relief="raised", bd=2,
            cursor="hand2", command=dialog.destroy,
        ).pack(side="left", padx=(10, 0))
        area.pack(fill="both", expand=True, padx=20, pady=8)
        refresh()

    # -- the health tab --------------------------------------------------

    def _build_health_tab(self) -> None:
        tk.Label(self.tab_health, text="The Health Check", font=self.font(20, "bold"), bg=BG, fg=INK).pack(
            anchor="w", pady=(12, 4)
        )
        tk.Label(
            self.tab_health, text=f"{health.STALE_LABEL} · {health.DUE_LABEL}",
            font=self.font(13, "bold"), bg=BG, fg=MUTED,
        ).pack(anchor="w")
        self.health_list = tk.Listbox(
            self.tab_health, font=self.font(14), bg=PANEL, fg=INK, height=6, relief="flat",
            highlightbackground=LINE, highlightthickness=2,
        )
        self.health_list.pack(fill="x", pady=(6, 10))
        tk.Label(
            self.tab_health, text="The Account Map — every account on its spoke from the email it hangs on",
            font=self.font(14, "bold"), bg=BG, fg=INK,
        ).pack(anchor="w", pady=(6, 4))
        self.map_text = tk.Text(
            self.tab_health, font=("Courier", 13), bg=PANEL, fg=INK, height=12, wrap="none",
            relief="flat", highlightbackground=LINE, highlightthickness=2,
        )
        self.map_text.pack(fill="both", expand=True)

    def _refresh_health(self) -> None:
        self.health_list.delete(0, "end")
        self.map_text.delete("1.0", "end")
        if not self.vault.is_open:
            self.health_list.insert("end", "Open the vault to see the stale keys and the Account Map.")
            return
        entries = self.vault.entries
        for entry in self.health.stale_entries(entries):
            self.health_list.insert("end", f"{health.STALE_LABEL}: {entry['site']} — {entry['username']}")
        for entry in self.health.due_for_test(entries):
            self.health_list.insert("end", f"{health.DUE_LABEL}: {entry['site']} — last verified {entry['last_verified'] or 'never'}")
        if not self.health_list.size():
            self.health_list.insert("end", "No stale keys and nothing due for a test opening.")
        self.map_text.insert("1.0", health.account_map_text(entries))

    # -- refresh and closing ---------------------------------------------

    def _refresh_all(self) -> None:
        if not self.is_on:
            return
        self._refresh_wallet()
        self._refresh_stores()
        self._refresh_vault()
        self._refresh_health()
        self._refresh_watch_label()
        self._refresh_alerts()

    def _on_close(self) -> None:
        if self.vault.is_open:
            self.vault.seal()
        self.root.destroy()


def main() -> None:
    vault_path = sys.argv[1] if len(sys.argv) > 1 else None
    root = tk.Tk()
    LedgerHandshakeFace(root, vault_path)
    root.mainloop()


if __name__ == "__main__":
    main()
```
