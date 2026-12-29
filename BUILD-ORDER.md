# BUILD ORDER — THE LEDGER HANDSHAKE

The merge of The Ledger and The Handshake, in one Python 3 program. This is the build order Ricky 2 studies and builds from: every file below is taken out whole, checked and counted by his Build tab.

The Handshake's vault and verifier engines were carried in unchanged from `the-handshake`, with their counted tests; what Ricky 2 builds here is the merged half — the one window, the ledger book, the wallet, the stores, the bell, the Health Check and the handshake bridge between the Ledger and the vault.

## file: README.md
```markdown
# THE LEDGER HANDSHAKE

**By AARPOTECH 1** — Captain Rick's store monitor, wallet and house vault in one program. The merge of The Ledger and The Handshake.

One line: *Every store on one page, every dollar counted, zero counted as zero — and every key kept.*

## What it does
- **The Ledger** — watches every store you put in it: listings (with the duplicate-listing alarm), traffic, sales, fees shown plain, payouts and their gates named in plain words, store health (a store that cannot take money is flagged CANNOT SELL, never silently counted). And it is the wallet: every store's money rolled into one total, money in by today / this week / this month / all time, **sales and donations in separate columns, always**, owner-entered cash in its own labeled rows. Every figure prints its source and the time it was read; anything not read says NOT READ.
- **The Handshake** — the vault (AES-256-GCM, master password derived in memory only and never stored, on-device), the Verifier's second gate (security question, one-time code list, or local confirm code, stored hashed inside the encrypted vault), and the Health Check (stale-key alarm, test-opening due list, Account Map).
- **One handshake between them** — the Ledger holds no passwords of its own: it asks the open vault for the key it needs, uses it, and keeps nothing.

## Status
FIRST MERGED BUILD — the Handshake's vault and verifier carried in with their counted tests; the merged window (`face.py`), the ledger book, wallet, stores, bell, Health Check and the handshake bridge built for the merge. The Gumroad and eBay readers join next; the roadmap at the bottom of the chat carries the steps.

To run: `pip install -r requirements.txt`, then `python3 face.py`. Tests: `python3 tests/test_vault.py`, `python3 tests/test_verifier.py`, `python3 tests/test_book.py`.

## Files
- `face.py` — the one window: ON/OFF switch, Wallet, Stores, Vault, Health
- `vault.py`, `verifier.py` — carried from The Handshake, engine unchanged
- `handshake_bridge.py` — the Ledger asks the open vault for a key and keeps nothing
- `book.py`, `wallet.py`, `stores.py`, `bell.py` — the Ledger: records, money screen, stores and health, alerts and sounds
- `health.py` — the Health Check: stale-key alarm and Account Map
- `tests/` — the counted tests

## House law carried in this repo
Master ON/OFF switch on the face · readable source · FCC NOTICE — RECEIVE-ONLY SOFTWARE in the paperwork (`FCC-NOTICE.txt`) · share-cookie with `COOKIE-CONSENT.txt` (an invitation, never data — no figure or key ever travels) · every maker thanked in `CREDITS.txt` · written for AI and human learning, to harm neither. The Ledger only reads the owner's own stores; it places no orders, moves no money, changes no listing. The vault opens only on the owner's own word.
```

## file: requirements.txt
```text
cryptography>=41
```


## file: handshake_bridge.py
```python
"""THE LEDGER HANDSHAKE — the handshake between the Ledger and the Vault.

The Ledger holds no passwords of its own: it asks the open Handshake vault
for the key it needs, uses it for that one read, and keeps nothing.
"""

from __future__ import annotations

import vault


class KeyUnavailable(Exception):
    """The vault is sealed, or holds no key for that store."""


def key_for(vault_obj: vault.Vault, site: str) -> str:
    """Ask the open vault for the key of a store. Nothing is cached or written."""
    if not vault_obj.is_open:
        raise KeyUnavailable("The vault is sealed — the Ledger holds no keys of its own.")
    wanted = str(site or "").strip().lower()
    if not wanted:
        raise KeyUnavailable("Name the store whose key is asked for.")
    for entry in vault_obj.entries:
        if str(entry.get("site", "")).strip().lower() == wanted and entry.get("password"):
            return entry["password"]
    raise KeyUnavailable(f"No key for {site} in the vault.")


def has_key(vault_obj: vault.Vault, site: str) -> bool:
    """True when the vault is open and holds a key for that store."""
    try:
        key_for(vault_obj, site)
        return True
    except KeyUnavailable:
        return False
```

## file: book.py
```python
"""THE LEDGER — the book: every figure counted, with its source and the time it was read.

House rules held here: sales and donations live in separate columns, always.
Owner-entered cash positions sit in their own labeled rows. A figure that was
not read says NOT READ, never a guess. Zero is counted as zero.
"""

from __future__ import annotations

import datetime
import json
import os

NOT_READ = "NOT READ"
OWNER_ENTERED = "OWNER-ENTERED"
KINDS = ("sale", "donation")


class BookError(Exception):
    """Something is wrong with the book or the record asked of it."""


def now_stamp() -> str:
    """The time a figure was read: local date and time, to the minute."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def default_book_path() -> str:
    """The book lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.book.json")


def _amount(value, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise BookError(f"{label} must be a number.")
    if number < 0:
        raise BookError(f"{label} cannot be negative.")
    return round(number, 2)


class Book:
    """The ledger book: sales, donations and owner-entered cash positions."""

    def __init__(self, data: dict | None = None):
        self._records: list[dict] = []
        self._cash: list[dict] = []
        self._next_id = 1
        if isinstance(data, dict):
            self._load(data)

    def _load(self, data: dict) -> None:
        for item in data.get("records", []):
            if not isinstance(item, dict):
                continue
            gross = _amount(item.get("amount", 0), "amount")
            fee = _amount(item.get("fees", 0), "fees")
            record = {
                "id": int(item.get("id", 0) or 0),
                "store": str(item.get("store", "")),
                "kind": item.get("kind") if item.get("kind") in KINDS else "sale",
                "item": str(item.get("item", "")),
                "amount": gross,
                "fees": fee,
                "net": round(gross - fee, 2),
                "source": str(item.get("source", OWNER_ENTERED)),
                "read_at": str(item.get("read_at", "")),
            }
            if record["id"] >= self._next_id:
                self._next_id = record["id"] + 1
            self._records.append(record)
        for item in data.get("cash", []):
            if not isinstance(item, dict):
                continue
            self._cash.append({
                "label": str(item.get("label", "")),
                "amount": _amount(item.get("amount", 0), "cash position"),
                "source": OWNER_ENTERED,
                "read_at": str(item.get("read_at", "")),
            })

    def to_dict(self) -> dict:
        return {"format": "ledger-book", "version": 1, "records": self._records, "cash": self._cash}

    def record(self, store, item, amount, fees=0.0, kind="sale", source=OWNER_ENTERED, read_at=None) -> dict:
        if kind not in KINDS:
            raise BookError("A record is a sale or a donation — nothing else.")
        store = str(store or "").strip()
        if not store:
            raise BookError("Every record names its store.")
        gross = _amount(amount, "amount")
        fee = _amount(fees, "fees")
        record = {
            "id": self._next_id,
            "store": store,
            "kind": kind,
            "item": str(item or "").strip() or "(unnamed)",
            "amount": gross,
            "fees": fee,
            "net": round(gross - fee, 2),
            "source": str(source or OWNER_ENTERED),
            "read_at": str(read_at or now_stamp()),
        }
        self._next_id += 1
        self._records.append(record)
        return dict(record)

    def cash_position(self, label, amount, read_at=None) -> dict:
        label = str(label or "").strip()
        if not label:
            raise BookError("Give the cash position its label (Cash App, PayPal, bank…).")
        row = {
            "label": label,
            "amount": _amount(amount, "cash position"),
            "source": OWNER_ENTERED,
            "read_at": str(read_at or now_stamp()),
        }
        self._cash.append(row)
        return dict(row)

    def records(self) -> list[dict]:
        return [dict(record) for record in self._records]

    def cash(self) -> list[dict]:
        return [dict(row) for row in self._cash]

    def stores(self) -> list[str]:
        names: list[str] = []
        for record in self._records:
            if record["store"] not in names:
                names.append(record["store"])
        return names


def load_book(path: str | None = None) -> Book:
    """Read the book from disk; a missing file is an empty book."""
    path = path or default_book_path()
    if not os.path.exists(path):
        return Book()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise BookError(f"The book could not be read: {exc}") from exc
    return Book(data)


def save_book(book: Book, path: str | None = None) -> None:
    """Write the book to disk, whole, in one move."""
    path = path or default_book_path()
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(book.to_dict(), handle, indent=2)
    os.replace(temporary, path)
```

## file: wallet.py
```python
"""THE LEDGER — the wallet: every store's money rolled into one counted total.

One total, counted once and counted right; money in by today / this week /
this month / all time; sales and donations in separate columns, always;
fees printed next to net; owner-entered cash positions in their own rows.
"""

from __future__ import annotations

import datetime

PERIODS = ("today", "this week", "this month", "all time")


def _date_of(stamp: str):
    try:
        return datetime.datetime.strptime(str(stamp)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _in_period(stamp: str, period: str, today: datetime.date) -> bool:
    if period == "all time":
        return True
    day = _date_of(stamp)
    if day is None:
        return False
    if period == "today":
        return day == today
    if period == "this week":
        monday = today - datetime.timedelta(days=today.weekday())
        return monday <= day <= today
    if period == "this month":
        return day.year == today.year and day.month == today.month
    return True


def totals(book, period: str = "all time", today: datetime.date | None = None) -> dict:
    """The money screen's figures for one period, per store and summed."""
    today = today or datetime.date.today()
    lines: dict[str, dict] = {}
    for record in book.records():
        if not _in_period(record["read_at"], period, today):
            continue
        line = lines.setdefault(record["store"], {
            "store": record["store"],
            "sales": 0.0,
            "donations": 0.0,
            "fees": 0.0,
            "net": 0.0,
            "sales_count": 0,
            "donation_count": 0,
        })
        if record["kind"] == "sale":
            line["sales"] = round(line["sales"] + record["amount"], 2)
            line["sales_count"] += 1
        else:
            line["donations"] = round(line["donations"] + record["amount"], 2)
            line["donation_count"] += 1
        line["fees"] = round(line["fees"] + record["fees"], 2)
        line["net"] = round(line["net"] + record["net"], 2)

    rows = sorted(lines.values(), key=lambda item: item["store"].lower())
    cash_rows = [dict(row) for row in book.cash() if _in_period(row["read_at"], period, today)]
    cash_total = round(sum(row["amount"] for row in cash_rows), 2)
    sales = round(sum(row["sales"] for row in rows), 2)
    donations = round(sum(row["donations"] for row in rows), 2)
    fees = round(sum(row["fees"] for row in rows), 2)
    net = round(sum(row["net"] for row in rows), 2)
    return {
        "period": period,
        "lines": rows,
        "sales": sales,
        "donations": donations,
        "fees": fees,
        "net": net,
        "cash": cash_rows,
        "cash_total": cash_total,
        "one_total": round(net + cash_total, 2),
    }
```


## file: stores.py
```python
"""THE LEDGER — the stores: every store on one page, health flagged in plain words.

A store that cannot take money is flagged CANNOT SELL, never silently counted.
A store whose health was not read says NOT READ. Two listings with the same
name on the same store are flagged by name. Readers join store by store and
each asks the open Handshake vault for its key.
"""

from __future__ import annotations

import datetime
import json
import os

CANNOT_SELL = "CANNOT SELL"
CAN_SELL = "CAN SELL"
NOT_READ = "NOT READ"
OWNER_ENTERED = "OWNER-ENTERED"


class StoreError(Exception):
    """Something is wrong with the store or the action asked of it."""


class RateLimited(Exception):
    """The store said stop — stop dead, never hammer."""

    def __init__(self, store: str, status: int):
        super().__init__(
            f"{store} answered {status} — rate limited. Stopped dead until the next sweep."
        )
        self.store = store
        self.status = status


def check_rate_limit(store: str, status: int | None) -> None:
    """Stop dead on any rate-limit answer (429 Too Many Requests, 503 Unavailable)."""
    if status in (429, 503):
        raise RateLimited(store, status)


def _now_stamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def default_stores_path() -> str:
    """The stores list lives beside the program, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.stores.json")


def flag_of(store: dict) -> str:
    """The store's health in plain words: CAN SELL, CANNOT SELL, or NOT READ."""
    can_sell = store.get("can_sell")
    if can_sell is True:
        return CAN_SELL
    if can_sell is False:
        return CANNOT_SELL
    return NOT_READ


def duplicate_listings(listings) -> list[str]:
    """Names that appear on two or more listings of the same store."""
    counts: dict[str, int] = {}
    for item in listings or []:
        name = str(item.get("name", "")).strip().lower() if isinstance(item, dict) else ""
        if name:
            counts[name] = counts.get(name, 0) + 1
    return sorted(name for name, count in counts.items() if count > 1)


class Stores:
    """The stores in the watch, kept in one small file on this device."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_stores_path()
        self._stores: list[dict] = []
        if data is None:
            data = self._read()
        for item in (data or {}).get("stores", []):
            if isinstance(item, dict) and str(item.get("name", "")).strip():
                self._stores.append({
                    "name": str(item["name"]).strip(),
                    "can_sell": item.get("can_sell") if item.get("can_sell") in (True, False) else None,
                    "health_note": str(item.get("health_note", NOT_READ)),
                    "source": str(item.get("source", NOT_READ)),
                    "read_at": str(item.get("read_at", "")),
                    "listings": [dict(listing) for listing in item.get("listings", []) if isinstance(listing, dict)],
                })

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "ledger-stores", "version": 1, "stores": self._stores}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def names(self) -> list[str]:
        return [store["name"] for store in self._stores]

    def get(self, name: str) -> dict | None:
        wanted = str(name or "").strip().lower()
        for store in self._stores:
            if store["name"].lower() == wanted:
                return dict(store)
        return None

    def rows(self) -> list[dict]:
        out = []
        for store in self._stores:
            row = dict(store)
            row["flag"] = flag_of(store)
            out.append(row)
        return out

    def add(self, name: str) -> dict:
        name = str(name or "").strip()
        if not name:
            raise StoreError("Give the store its name.")
        if self.get(name) is not None:
            raise StoreError(f"{name} is already in the watch.")
        store = {
            "name": name,
            "can_sell": None,
            "health_note": NOT_READ,
            "source": NOT_READ,
            "read_at": "",
            "listings": [],
        }
        self._stores.append(store)
        self.save()
        return dict(store)

    def _index(self, name: str) -> int:
        for index, store in enumerate(self._stores):
            if store["name"].lower() == str(name or "").strip().lower():
                return index
        raise StoreError(f"{name} is not in the watch yet.")

    def set_health(self, name: str, can_sell: bool, note: str, source: str, read_at: str | None = None) -> dict:
        index = self._index(name)
        self._stores[index]["can_sell"] = bool(can_sell)
        self._stores[index]["health_note"] = str(note or ("checkout live" if can_sell else "cannot take money"))
        self._stores[index]["source"] = str(source or NOT_READ)
        self._stores[index]["read_at"] = str(read_at or _now_stamp())
        self.save()
        return dict(self._stores[index])

    def set_listings(self, name: str, listings, source: str, read_at: str | None = None) -> list[str]:
        """Store a store's listings; returns the names that are listed twice."""
        index = self._index(name)
        self._stores[index]["listings"] = [dict(item) for item in listings if isinstance(item, dict)]
        self._stores[index]["source"] = str(source or NOT_READ)
        self._stores[index]["read_at"] = str(read_at or _now_stamp())
        self.save()
        return duplicate_listings(self._stores[index]["listings"])
```

## file: bell.py
```python
"""THE LEDGER HANDSHAKE — the bell: alerts and sounds for everything that moves.

Report on change only. The first sale on any store rings loud and names the
store, the item and the amount; every sale after rings softer.
"""

from __future__ import annotations

import datetime

FIRST_SALE = "first sale"
ALERT_KINDS = (
    "payout landed",
    "gate changed",
    "duplicate listing",
    "store dark",
    "price changed",
    "first sale",
    "sale",
)


class Bell:
    """Rings for the owner: keeps the alerts, and calls the sound."""

    def __init__(self, sound=None):
        self._sound = sound
        self._alerts: list[dict] = []

    def _ring(self, loud: bool) -> None:
        if callable(self._sound):
            self._sound(loud)

    def _add(self, kind: str, message: str) -> dict:
        alert = {
            "kind": kind,
            "message": message,
            "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self._alerts.append(alert)
        return dict(alert)

    def alert(self, kind: str, message: str) -> dict:
        """An alert for something that changed. Unknown kinds are refused."""
        if kind not in ALERT_KINDS:
            raise ValueError(f"Unknown alert kind: {kind!r}")
        self._ring(False)
        return self._add(kind, message)

    def sale(self, store: str, item: str, amount: float, first: bool) -> dict:
        """A sale rang the bell: loud for the first sale on a store, softer after."""
        message = f"{store}: {'FIRST SALE — ' if first else ''}{item} — ${float(amount):.2f}"
        self._ring(bool(first))
        return self._add(FIRST_SALE if first else "sale", message)

    def alerts(self) -> list[dict]:
        return [dict(alert) for alert in self._alerts]
```

## file: health.py
```python
"""THE HANDSHAKE — the Health Check: the stale-key alarm and the Account Map.

A key a site refused is marked rejected in one tap and flagged until it is
replaced. A key untouched for a year is marked for a test opening. The
Account Map draws every account on its spoke from the email it hangs on,
with the exact username and the road each site signs in by.
"""

from __future__ import annotations

import datetime
import json
import os

STALE_LABEL = "STALE KEY — REJECTED"
DUE_LABEL = "DUE FOR A TEST OPENING"
TEST_AFTER_DAYS = 365


def today_date() -> datetime.date:
    return datetime.date.today()


def default_health_path() -> str:
    """The stale marks live beside the vault, on the owner's own device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.health.json")


class Health:
    """The stale marks. No passwords here — only which site's key was refused, and when."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_health_path()
        if data is None:
            data = self._read()
        rejected = data.get("rejected", {}) if isinstance(data, dict) else {}
        self._rejected: dict[str, str] = {}
        if isinstance(rejected, dict):
            for site, stamp in rejected.items():
                if str(site).strip():
                    self._rejected[str(site).strip().lower()] = str(stamp)

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {"format": "handshake-health", "version": 1, "rejected": self._rejected}
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    def mark_rejected(self, site: str, when: datetime.date | None = None) -> None:
        key = str(site or "").strip().lower()
        if not key:
            raise ValueError("Name the site whose key was refused.")
        self._rejected[key] = (when or today_date()).isoformat()
        self.save()

    def clear_rejected(self, site: str) -> None:
        key = str(site or "").strip().lower()
        if key in self._rejected:
            del self._rejected[key]
            self.save()

    def is_rejected(self, site: str) -> bool:
        return str(site or "").strip().lower() in self._rejected

    def stale_entries(self, entries) -> list[dict]:
        """Entries whose key was refused and not yet replaced."""
        return [dict(entry) for entry in entries if self.is_rejected(entry.get("site", ""))]

    def due_for_test(self, entries, today: datetime.date | None = None) -> list[dict]:
        """Entries untouched for a year, or never verified — test opening due."""
        today = today or today_date()
        due = []
        for entry in entries:
            try:
                last = datetime.date.fromisoformat(str(entry.get("last_verified", ""))[:10])
            except ValueError:
                due.append(dict(entry))
                continue
            if (today - last).days >= TEST_AFTER_DAYS:
                due.append(dict(entry))
        return due


def anchor_of(entry: dict) -> str:
    """The account an entry hangs on: its email, else its username."""
    email = str(entry.get("email", "")).strip()
    if email:
        return email
    return str(entry.get("username", "")).strip() or "(no account named)"


def account_map(entries) -> dict:
    """Every account on its spoke from the anchor it hangs on."""
    spokes: dict[str, list[dict]] = {}
    for entry in entries:
        anchor = anchor_of(entry)
        spokes.setdefault(anchor, []).append({
            "site": str(entry.get("site", "")).strip() or "(no site)",
            "username": str(entry.get("username", "")).strip() or "(no username)",
            "sign_in": str(entry.get("sign_in", "")).strip() or "password",
            "linked_accounts": str(entry.get("linked_accounts", "")).strip(),
        })
    return spokes


def account_map_text(entries) -> str:
    """The Account Map as plain lines: the anchor at the center, each account on its spoke."""
    spokes = account_map(entries)
    if not spokes:
        return "No accounts in the vault yet — the map is empty."
    lines = []
    for anchor in sorted(spokes, key=str.lower):
        lines.append(anchor)
        items = sorted(spokes[anchor], key=lambda item: item["site"].lower())
        for index, item in enumerate(items):
            branch = "`-" if index == len(items) - 1 else "|-"
            line = f"  {branch} {item['site']} — {item['username']} — signs in: {item['sign_in']}"
            if item["linked_accounts"]:
                line += f" ({item['linked_accounts']})"
            lines.append(line)
        lines.append("")
    return "\n".join(lines).rstrip()
```


## file: tests/test_book.py
```python
"""Tests for the merged half — counted and reported.

Run:  python3 tests/test_book.py
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bell  # noqa: E402
import book  # noqa: E402
import handshake_bridge  # noqa: E402
import health  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402
import wallet  # noqa: E402

DAY = datetime.date(2026, 12, 29)


class LedgerTests(unittest.TestCase):
    def _sample_book(self) -> book.Book:
        b = book.Book()
        b.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
        b.record("Gumroad", "tip jar", 20.0, 1.0, kind="donation", read_at="2026-12-29 10:00")
        b.record("eBay", "capacitor kit", 10.0, 1.3, kind="sale", read_at="2026-11-15 12:00")
        b.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")
        return b

    def test_sales_and_donations_kept_separate(self) -> None:
        t = wallet.totals(self._sample_book(), "all time", today=DAY)
        self.assertEqual(t["sales"], 15.0)
        self.assertEqual(t["donations"], 20.0)
        self.assertEqual(t["fees"], 2.8)
        self.assertEqual(t["net"], 32.2)
        gumroad = [line for line in t["lines"] if line["store"] == "Gumroad"][0]
        self.assertEqual(gumroad["sales"], 5.0)
        self.assertEqual(gumroad["donations"], 20.0)

    def test_owner_entered_cash_in_its_own_row_and_total(self) -> None:
        t = wallet.totals(self._sample_book(), "all time", today=DAY)
        self.assertEqual(len(t["cash"]), 1)
        self.assertEqual(t["cash"][0]["source"], book.OWNER_ENTERED)
        self.assertEqual(t["cash_total"], 100.0)
        self.assertEqual(t["sales"], 15.0)
        self.assertEqual(t["one_total"], 132.2)

    def test_periods_cut_right(self) -> None:
        b = self._sample_book()
        today = wallet.totals(b, "today", today=DAY)
        self.assertEqual(today["sales"], 5.0)
        self.assertEqual(today["donations"], 20.0)
        self.assertEqual(len(today["lines"]), 1)
        month = wallet.totals(b, "this month", today=DAY)
        self.assertEqual(month["sales"], 5.0)
        self.assertEqual(month["cash_total"], 100.0)
        week = wallet.totals(b, "this week", today=DAY)
        self.assertEqual(week["sales"], 5.0)
        old = wallet.totals(b, "all time", today=DAY)
        self.assertEqual(old["sales"], 15.0)

    def test_book_error_on_bad_record(self) -> None:
        b = book.Book()
        with self.assertRaises(book.BookError):
            b.record("", "x", 1.0)
        with self.assertRaises(book.BookError):
            b.record("Gumroad", "x", 1.0, kind="gift")
        with self.assertRaises(book.BookError):
            b.record("Gumroad", "x", -3)

    def test_book_saves_and_loads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.book.json")
            book.save_book(self._sample_book(), path)
            loaded = book.load_book(path)
            self.assertEqual(len(loaded.records()), 3)
            self.assertEqual(len(loaded.cash()), 1)
            self.assertEqual(loaded.records()[0]["net"], 4.5)

    def test_zero_counted_as_zero(self) -> None:
        b = book.Book()
        t = wallet.totals(b, "all time", today=DAY)
        self.assertEqual(t["sales"], 0.0)
        self.assertEqual(t["donations"], 0.0)
        self.assertEqual(t["one_total"], 0.0)

    def test_first_sale_bell_rings_loud(self) -> None:
        rung: list[bool] = []
        b = bell.Bell(rung.append)
        first = b.sale("Gumroad", "Total Defrag (PDF)", 5.0, True)
        second = b.sale("Gumroad", "Total Defrag (PDF)", 5.0, False)
        self.assertEqual(rung, [True, False])
        self.assertEqual(first["kind"], "first sale")
        self.assertEqual(second["kind"], "sale")
        self.assertIn("FIRST SALE", first["message"])
        with self.assertRaises(ValueError):
            b.alert("not a kind", "x")

    def test_store_flags_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            s = stores.Stores(os.path.join(tmp, "ledger.stores.json"))
            s.add("Gumroad")
            self.assertEqual(stores.flag_of(s.get("Gumroad")), stores.NOT_READ)
            s.set_health("Gumroad", False, "one form field outstanding", stores.OWNER_ENTERED)
            self.assertEqual(stores.flag_of(s.get("Gumroad")), stores.CANNOT_SELL)
            dups = s.set_listings(
                "Gumroad",
                [{"name": "Total Defrag (PDF)", "price": 5}, {"name": "Total Defrag (PDF)", "price": 5}],
                "Gumroad API",
            )
            self.assertEqual(dups, ["total defrag (pdf)"])
            with self.assertRaises(stores.RateLimited):
                stores.check_rate_limit("Gumroad", 429)
            stores.check_rate_limit("Gumroad", 200)


class WeddingTests(unittest.TestCase):
    def test_bridge_asks_open_vault_and_keeps_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v = vault.Vault(os.path.join(tmp, "handshake.vault"))
            v.create("master-password-1")
            entry = vault.blank_entry()
            entry.update({"site": "Gumroad", "username": "aarpotech1", "password": "gum-key-1"})
            v.add_entry(entry)
            self.assertEqual(handshake_bridge.key_for(v, "gumroad"), "gum-key-1")
            v.seal()
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                handshake_bridge.key_for(v, "Gumroad")
            v.open("master-password-1")
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                handshake_bridge.key_for(v, "eBay")

    def test_stale_alarm_due_list_and_account_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            h = health.Health(os.path.join(tmp, "handshake.health.json"))
            entries = [
                {"site": "github.com", "username": "aarpotech1", "email": "rick@example.com",
                 "sign_in": "code by email", "linked_accounts": "", "last_verified": "2026-12-20"},
                {"site": "itch.io", "username": "aarpoman1", "email": "rick@example.com",
                 "sign_in": "Google", "linked_accounts": "signs in through GitHub aarpoman1",
                 "last_verified": "2024-01-01"},
            ]
            h.mark_rejected("github.com")
            self.assertTrue(h.is_rejected("GitHub.com"))
            self.assertEqual(len(h.stale_entries(entries)), 1)
            self.assertEqual([e["site"] for e in h.due_for_test(entries, today=DAY)], ["itch.io"])
            text = health.account_map_text(entries)
            self.assertIn("rick@example.com", text)
            self.assertIn("github.com — aarpotech1 — signs in: code by email", text)
            h.clear_rejected("github.com")
            self.assertEqual(h.stale_entries(entries), [])


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(LedgerTests))
    suite.addTests(loader.loadTestsFromTestCase(WeddingTests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — merged tests: {total} run, {passed} passed, "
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

import sys
import tkinter as tk
from tkinter import messagebox, ttk

import bell
import book
import handshake_bridge
import health
import stores
import vault
import verifier
import wallet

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

    # -- the tabs --------------------------------------------------------

    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self.body)
        self.tab_wallet = tk.Frame(self.notebook, bg=BG)
        self.tab_stores = tk.Frame(self.notebook, bg=BG)
        self.tab_vault = tk.Frame(self.notebook, bg=BG)
        self.tab_health = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.tab_wallet, text="Wallet")
        self.notebook.add(self.tab_stores, text="Stores")
        self.notebook.add(self.tab_vault, text="Vault")
        self.notebook.add(self.tab_health, text="Health")
        self._build_wallet_tab()
        self._build_stores_tab()
        self._build_vault_tab()
        self._build_health_tab()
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
            ("net", "Net"), ("cash_total", "Owner-entered cash"),
        ):
            cell = tk.Frame(figures, bg=PANEL)
            cell.pack(side="left", padx=(0, 26))
            tk.Label(cell, text=title, font=self.font(12, "bold"), bg=PANEL, fg=MUTED).pack(anchor="w")
            value = tk.Label(cell, text="$0.00", font=self.font(20, "bold"), bg=PANEL, fg=INK)
            value.pack(anchor="w")
            self.wallet_figures[key] = value

        self.wallet_tree = self._make_tree(
            self.tab_wallet, ("store", "sales", "donations", "fees", "net"),
            ("Store", "Sales", "Donations", "Fees", "Net"), height=6,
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
        data = wallet.totals(self.book, self.period_var.get())
        self.one_total_label.config(text=f"${data['one_total']:.2f}")
        for key in ("sales", "donations", "fees", "net", "cash_total"):
            self.wallet_figures[key].config(text=f"${data[key]:.2f}")
        for tree in (self.wallet_tree, self.cash_tree):
            for item in tree.get_children():
                tree.delete(item)
        for line in data["lines"]:
            self.wallet_tree.insert("", "end", values=(
                line["store"], f"${line['sales']:.2f}", f"${line['donations']:.2f}",
                f"${line['fees']:.2f}", f"${line['net']:.2f}",
            ))
        for row in data["cash"]:
            self.cash_tree.insert("", "end", values=(row["label"], f"${row['amount']:.2f}", row["read_at"]))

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
            ("Check Key in Vault", self._check_key),
        ):
            tk.Button(
                top, text=text, font=self.font(12, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(side="left", padx=(8, 0))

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
            if options:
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
            except (book.BookError, stores.StoreError, ValueError, KeyError) as exc:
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

    # -- the vault tab (the Handshake) -----------------------------------

    def _build_vault_tab(self) -> None:
        holder = tk.Frame(self.tab_vault, bg=BG)
        holder.pack(fill="both", expand=True)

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
            activestyle="none", width=28, height=14, exportselection=False, relief="flat",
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
        ):
            tk.Button(
                left, text=text, font=self.font(13, "bold"), bg="#e2dac6", fg=INK,
                activebackground="#d6cdb6", padx=8, pady=6, relief="raised", bd=2,
                cursor="hand2", command=command,
            ).pack(fill="x", pady=(6 if text == "New Entry" else 3, 0))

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
        self._load_form(self.vault.entries[self.selected_index])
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
