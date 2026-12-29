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
