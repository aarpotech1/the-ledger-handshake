# BUILD ORDER 2 — THE LEDGER HANDSHAKE: eBay, the Watch, the Wallet

The finishing order for The Ledger Handshake, built by Ricky 2 on top of the merged program already standing. Every file below is taken out whole, checked and counted by his Build tab: the eBay reader, the Watch, the wallet's pending payouts, the Gumroad reader's new-sales list for the first-sale bell, the merged window that ties them together, and their counted tests.

## file: ebay.py
```python
"""THE LEDGER HANDSHAKE — the eBay reader: read the owner's own eBay store.

Official road first: eBay's own Sell and Finances APIs, used at ordinary
rates. The token is asked of the open Handshake vault for this one read and
kept nowhere. Every figure carries its source and the time it was read; a
figure that could not be read says NOT READ, never a guess. Any rate-limit
answer stops the read dead — no hammering, ever. The Ledger only reads: it
places no orders, moves no money, changes no listing.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import book
import handshake_bridge
import stores

STORE = "eBay"
SOURCE = "eBay API"
API_ROOT = "https://api.ebay.com"
TIMEOUT = 20
MAX_PAGES = 100
PAGE_SIZE = 100
PAYOUT_GATE_UNREAD = (
    "eBay's Finances API did not answer the payouts read — the balance and its gates live on "
    "the eBay Seller Hub, the owner's to read"
)


class ReadFailed(Exception):
    """eBay could not be reached at all."""


def _fetch(url: str, token: str, timeout: int = TIMEOUT) -> tuple[int, dict]:
    """One ordinary GET with the owner's OAuth token. An error status is data, not an exception."""
    request = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, _body(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _body(exc.read())
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ReadFailed(f"eBay could not be reached: {exc}") from exc


def _body(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _money(value) -> float | None:
    """eBay speaks in decimal strings of dollars; the Ledger counts dollars to the cent."""
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _figure(value, source: str, read_at: str) -> dict:
    return {"value": value, "source": source, "read_at": read_at}


def _not_read(read_at: str) -> dict:
    return _figure(stores.NOT_READ, SOURCE, read_at)


def _ask(fetch, url: str, reading: dict, what: str):
    """One read, with an unreachable eBay noted in plain words; None when it failed."""
    try:
        return fetch(url)
    except ReadFailed as exc:
        reading["notes"].append(f"{what} could not be read: {exc}")
        return None


def _item_price(item: dict) -> float | None:
    offers = item.get("offers")
    if isinstance(offers, list):
        for offer in offers:
            if isinstance(offer, dict) and isinstance(offer.get("price"), dict):
                value = _money(offer["price"].get("value"))
                if value is not None:
                    return value
    price = item.get("price")
    if isinstance(price, dict):
        return _money(price.get("value"))
    if price is not None:
        return _money(price)
    return None


def read(token: str, get=None, now=None) -> dict:
    """Read the eBay store with the owner's token.

    Returns the figures — each stamped with its source and read time — the
    order rows to record, the store's health, and plain notes on anything
    eBay did not answer. A rate-limit answer raises stores.RateLimited and
    stops the read dead: nothing more is asked of eBay.
    """
    fetch = get or (lambda url: _fetch(url, token))
    read_at = now or book.now_stamp()
    figures = {
        "listings": _not_read(read_at),
        "duplicates": _not_read(read_at),
        "traffic": _not_read(read_at),
        "sales": _not_read(read_at),
        "fees": _not_read(read_at),
        "net": _not_read(read_at),
        "payouts": _not_read(read_at),
        "payout_gate": _not_read(read_at),
    }
    reading = {
        "store": STORE,
        "source": SOURCE,
        "read_at": read_at,
        "figures": figures,
        "listings": [],
        "duplicates": [],
        "sales_rows": [],
        "health": None,
        "health_note": stores.NOT_READ,
        "notes": [],
    }

    # -- listings, with the duplicate-listing alarm ----------------------

    items: list[dict] = []
    read_listings = False
    offset = 0
    pages = 0
    while pages < MAX_PAGES:
        pages += 1
        answer = _ask(
            fetch,
            f"{API_ROOT}/sell/inventory/v1/inventory_item?limit={PAGE_SIZE}&offset={offset}",
            reading,
            "The listings read",
        )
        if answer is None:
            break
        status, body = answer
        stores.check_rate_limit(STORE, status)
        batch = body.get("inventoryItems") if isinstance(body, dict) else None
        if status != 200 or not isinstance(batch, list):
            reading["notes"].append(f"eBay answered {status} to the listings read — listings are NOT READ.")
            break
        read_listings = True
        items.extend(batch)
        offset += len(batch)
        if len(batch) < PAGE_SIZE:
            break

    if read_listings:
        listings = []
        views: int | None = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            product = item.get("product") if isinstance(item.get("product"), dict) else {}
            name = str(product.get("title", "")).strip() or str(item.get("sku", "")).strip()
            listings.append({"name": name, "price": _item_price(item)})
            raw_views = item.get("views")
            if views is not None:
                if isinstance(raw_views, (int, float)) and not isinstance(raw_views, bool):
                    views += int(raw_views)
                else:
                    views = None
        reading["listings"] = listings
        figures["listings"] = _figure(len(listings), SOURCE, read_at)
        dupes = stores.duplicate_listings(listings)
        reading["duplicates"] = dupes
        figures["duplicates"] = _figure(len(dupes), SOURCE, read_at)
        if dupes:
            reading["notes"].append("Duplicate listings flagged: " + ", ".join(dupes))
        if views is not None:
            figures["traffic"] = _figure(views, SOURCE, read_at)
        else:
            reading["notes"].append("eBay gave no views to this read — traffic is NOT READ.")
        priced = [item for item in listings if item["price"] is not None and item["price"] > 0]
        if priced:
            reading["health"] = True
            reading["health_note"] = f"{len(priced)} live listing(s) at a price — checkout readable on eBay"
        else:
            reading["health"] = False
            reading["health_note"] = (
                "no live listing at a price — a store that cannot take money is flagged CANNOT SELL"
            )

    # -- orders and fees, page by page, stopping dead on a rate limit ----

    sales_rows: list[dict] = []
    sales_total = 0.0
    fees_total = 0.0
    read_orders = False
    fees_unread = False
    offset = 0
    pages = 0
    while pages < MAX_PAGES:
        pages += 1
        answer = _ask(
            fetch,
            f"{API_ROOT}/sell/fulfillment/v1/order?limit={PAGE_SIZE}&offset={offset}",
            reading,
            "The orders read",
        )
        if answer is None:
            break
        status, body = answer
        stores.check_rate_limit(STORE, status)
        orders = body.get("orders") if isinstance(body, dict) else None
        if status != 200 or not isinstance(orders, list):
            reading["notes"].append(f"eBay answered {status} to the orders read — sales are NOT READ.")
            break
        read_orders = True
        for order in orders:
            if not isinstance(order, dict):
                continue
            summary = order.get("pricingSummary") if isinstance(order.get("pricingSummary"), dict) else {}
            fee_block = summary.get("totalMarketplaceFee")
            order_fee = _money(fee_block.get("value")) if isinstance(fee_block, dict) else None
            if order_fee is None:
                fees_unread = True
                order_fee = 0.0
            parsed: list[tuple[str, float]] = []
            line_items = order.get("lineItems") if isinstance(order.get("lineItems"), list) else []
            for line in line_items:
                if not isinstance(line, dict):
                    continue
                cost = line.get("lineItemCost")
                amount = _money(cost.get("value")) if isinstance(cost, dict) else None
                if amount is None:
                    continue
                parsed.append((str(line.get("title", "")).strip() or "(unnamed)", amount))
            if not parsed:
                total_block = summary.get("total")
                amount = _money(total_block.get("value")) if isinstance(total_block, dict) else None
                if amount is None:
                    continue
                parsed.append((str(order.get("orderId", "")).strip() or "(unnamed order)", amount))
            stamp = str(order.get("creationDate", ""))[:16].replace("T", " ").strip() or read_at
            for index, (title, amount) in enumerate(parsed):
                fee_share = order_fee if index == 0 else 0.0
                sales_rows.append({
                    "item": title,
                    "amount": amount,
                    "fees": fee_share,
                    "net": round(amount - fee_share, 2),
                    "read_at": stamp,
                })
                sales_total = round(sales_total + amount, 2)
                fees_total = round(fees_total + fee_share, 2)
        offset += len(orders)
        if len(orders) < PAGE_SIZE:
            break
    if read_orders:
        figures["sales"] = _figure(sales_total, SOURCE, read_at)
        reading["sales_rows"] = sales_rows
        if fees_unread:
            reading["notes"].append("eBay gave no marketplace fee on every order — fees and net are NOT READ.")
        else:
            figures["fees"] = _figure(fees_total, SOURCE, read_at)
            figures["net"] = _figure(round(sales_total - fees_total, 2), SOURCE, read_at)

    # -- payouts, with their gates named in plain words ------------------

    answer = _ask(fetch, f"{API_ROOT}/sell/finances/v1/payout?limit={PAGE_SIZE}", reading, "The payouts read")
    if answer is not None:
        status, body = answer
        stores.check_rate_limit(STORE, status)
        rows = body.get("payouts") if isinstance(body, dict) else None
        if status == 200 and isinstance(rows, list):
            pending = 0.0
            gates: list[str] = []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                block = row.get("amount")
                amount = _money(block.get("value")) if isinstance(block, dict) else _money(block)
                if amount is None:
                    continue
                status_text = str(row.get("payoutStatus", "")).strip()
                if status_text.upper() in ("SUCCEEDED", "PAID", "COMPLETED", "SENT"):
                    continue
                pending = round(pending + amount, 2)
                gates.append(f"payout status {status_text or 'unnamed'}")
            figures["payouts"] = _figure(pending, SOURCE, read_at)
            figures["payout_gate"] = _figure(
                "; ".join(sorted(set(gates))) if gates else "no gate named — pending payouts stand open",
                SOURCE,
                read_at,
            )
        else:
            reading["notes"].append(
                f"eBay answered {status} to the payouts read — the balance and its gates are NOT READ here."
            )
            figures["payout_gate"] = _figure(PAYOUT_GATE_UNREAD, SOURCE, read_at)

    return reading


def refresh(vault_obj, stores_reg: stores.Stores, book_obj: book.Book, get=None, now=None) -> dict:
    """Ask the vault for the eBay key, read the store once, and put the figures in the Ledger."""
    token = handshake_bridge.key_for(vault_obj, STORE)
    reading = read(token, get=get, now=now)
    if stores_reg.get(STORE) is None:
        stores_reg.add(STORE)
    stores_reg.set_reading(STORE, {
        "read_at": reading["read_at"],
        "source": SOURCE,
        "figures": reading["figures"],
        "notes": reading["notes"],
    })
    if isinstance(reading["figures"]["listings"]["value"], int):
        stores_reg.set_listings(STORE, reading["listings"], SOURCE, reading["read_at"])
    if reading["health"] is not None:
        stores_reg.set_health(STORE, reading["health"], reading["health_note"], SOURCE, reading["read_at"])

    known = {
        (record["store"], record["item"], record["amount"], record["read_at"])
        for record in book_obj.records()
        if record["source"] == SOURCE
    }
    recorded = 0
    new_sales: list[dict] = []
    for row in reading["sales_rows"]:
        marker = (STORE, row["item"], row["amount"], row["read_at"])
        if marker in known:
            continue
        new_sales.append(book_obj.record(
            STORE, row["item"], row["amount"], row["fees"], kind="sale", source=SOURCE, read_at=row["read_at"]
        ))
        known.add(marker)
        recorded += 1
    return {"reading": reading, "recorded": recorded, "new_sales": new_sales}


def _money_text(value) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"${float(value):.2f}"
    return str(value)


def reading_lines(reading: dict) -> list[str]:
    """The reading in plain words: every figure with its source and the time it was read."""
    figures = reading.get("figures", {}) if isinstance(reading.get("figures"), dict) else {}

    def show(key: str, label: str, money: bool = True) -> str:
        figure = figures.get(key)
        if not isinstance(figure, dict):
            return f"{label}: {stores.NOT_READ}"
        value = figure.get("value")
        text = _money_text(value) if money else str(value)
        return f"{label}: {text}   [{figure.get('source', SOURCE)} · read {figure.get('read_at', stores.NOT_READ)}]"

    health = reading.get("health")
    health_text = stores.CAN_SELL if health is True else stores.CANNOT_SELL if health is False else stores.NOT_READ
    lines = [
        f"{STORE} — read at {reading.get('read_at', stores.NOT_READ)}, source {reading.get('source', SOURCE)}",
        show("listings", "Live listings", money=False),
        show("duplicates", "Duplicate listings flagged", money=False),
        show("traffic", "Traffic (views)", money=False),
        show("sales", "Sales"),
        show("fees", "Fees kept by eBay"),
        show("net", "Net"),
        show("payouts", "Pending payouts"),
        show("payout_gate", "Payout gate", money=False),
        f"Store health: {health_text} — {reading.get('health_note', stores.NOT_READ)}",
    ]
    for note in reading.get("notes", []):
        lines.append("Note: " + str(note))
    return lines
```

## file: watch.py
```python
"""THE LEDGER HANDSHAKE — the Watch: the sweep on the owner's schedule, and report on change only.

A sweep at the time the owner sets (08:46 by default) and a full read
whenever the book opens. Silence when nothing moved; an alert the moment
something does: a payout landed, a gate opened or shut, a duplicate listing,
a store gone dark, a listing's price changed. The first sale on any store
rings loud — that bell lives in face.py, and bell.py carries the alert.
"""

from __future__ import annotations

import datetime
import json
import os

DEFAULT_SWEEP_AT = "08:46"
DEFAULT_DARK_HOURS = 24
NOT_READ = "NOT READ"


def _now() -> datetime.datetime:
    return datetime.datetime.now()


def default_watch_path() -> str:
    """The Watch's settings and snapshots live beside the program, on the owner's device."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.watch.json")


def parse_time(text: str) -> datetime.time:
    """'HH:MM' in 24 hours; anything else is refused plainly."""
    parts = str(text or "").strip().split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError("The sweep time is written HH:MM, in 24 hours (08:46 is the house's morning check).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("The sweep time is written HH:MM, in 24 hours (08:46 is the house's morning check).")
    return datetime.time(hour, minute)


def _pending_value(figures: dict) -> float | None:
    figure = figures.get("payouts") if isinstance(figures, dict) else None
    value = figure.get("value") if isinstance(figure, dict) else None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 2)
    return None


def _figure_value(figures: dict, key: str):
    figure = figures.get(key) if isinstance(figures, dict) else None
    return figure.get("value") if isinstance(figure, dict) else None


def _price_signature(listings) -> str:
    parts = []
    for item in listings or []:
        if isinstance(item, dict):
            name = str(item.get("name", "")).strip().lower()
            price = item.get("price")
            if name:
                parts.append(f"{name}={price}")
    return "|".join(sorted(parts))


class Watch:
    """The schedule, the dark span, and the last snapshot of every store."""

    def __init__(self, path: str | None = None, data: dict | None = None):
        self.path = path or default_watch_path()
        if data is None:
            data = self._read()
        data = data if isinstance(data, dict) else {}
        self.sweep_at = str(data.get("sweep_at", DEFAULT_SWEEP_AT))
        self.dark_after_hours = int(data.get("dark_after_hours", DEFAULT_DARK_HOURS) or DEFAULT_DARK_HOURS)
        self.last_sweep = str(data.get("last_sweep", ""))
        self._snapshots = data.get("snapshots") if isinstance(data.get("snapshots"), dict) else {}
        parse_time(self.sweep_at)

    def _read(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self) -> None:
        payload = {
            "format": "ledger-watch",
            "version": 1,
            "sweep_at": self.sweep_at,
            "dark_after_hours": self.dark_after_hours,
            "last_sweep": self.last_sweep,
            "snapshots": self._snapshots,
        }
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        os.replace(temporary, self.path)

    # -- the schedule ----------------------------------------------------

    def set_sweep_at(self, text: str) -> None:
        parse_time(text)
        self.sweep_at = str(text).strip().zfill(5)
        self.save()

    def set_dark_after_hours(self, value) -> None:
        try:
            hours = int(str(value).strip())
        except (TypeError, ValueError):
            raise ValueError("The dark span is a whole number of hours (24 is the house's default).")
        if hours < 1:
            raise ValueError("The dark span is at least one hour.")
        self.dark_after_hours = hours
        self.save()

    def due(self, now: datetime.datetime | None = None) -> bool:
        """True when today's sweep time has come and today's sweep has not yet run."""
        now = now or _now()
        if self.last_sweep[:10] == now.date().isoformat():
            return False
        return now.time() >= parse_time(self.sweep_at)

    def mark_swept(self, now: datetime.datetime | None = None) -> None:
        now = now or _now()
        self.last_sweep = now.isoformat(timespec="minutes")
        self.save()

    # -- report on change only -------------------------------------------

    def observe(self, store: str, reading: dict, now: datetime.datetime | None = None) -> list[dict]:
        """Compare a fresh reading with the last snapshot; alert only on what changed."""
        now = now or _now()
        figures = reading.get("figures", {}) if isinstance(reading, dict) else {}
        pending = _pending_value(figures)
        gate = _figure_value(figures, "payout_gate")
        duplicates = _figure_value(figures, "duplicates")
        prices = _price_signature(reading.get("listings", []))
        health = reading.get("health")
        previous = self._snapshots.get(store)
        previous = previous if isinstance(previous, dict) else {}
        alerts: list[dict] = []

        before_pending = previous.get("pending")
        if isinstance(before_pending, (int, float)) and before_pending > 0 and pending == 0.0:
            alerts.append({
                "kind": "payout landed",
                "message": f"{store}: payout landed — pending went from ${before_pending:.2f} to $0.00",
            })
        before_gate = previous.get("gate")
        if isinstance(gate, str) and gate != NOT_READ and before_gate and gate != before_gate:
            alerts.append({
                "kind": "gate changed",
                "message": f"{store}: payout gate changed — {before_gate} → {gate}",
            })
        before_dupes = previous.get("duplicates")
        if (isinstance(duplicates, int) and not isinstance(duplicates, bool)
                and isinstance(before_dupes, int) and duplicates > before_dupes):
            alerts.append({
                "kind": "duplicate listing",
                "message": f"{store}: {duplicates} duplicate listing(s) flagged",
            })
        if prices and previous.get("prices") and prices != previous["prices"]:
            alerts.append({"kind": "price changed", "message": f"{store}: a listing's price changed"})

        last_good = previous.get("last_good")
        dark_reported = bool(previous.get("dark_reported"))
        if health is None:
            if isinstance(last_good, str) and last_good:
                try:
                    good_at = datetime.datetime.fromisoformat(last_good)
                except ValueError:
                    good_at = None
                if good_at and (now - good_at).total_seconds() >= self.dark_after_hours * 3600 and not dark_reported:
                    alerts.append({
                        "kind": "store dark",
                        "message": f"{store}: no readable data for {self.dark_after_hours} hour(s) — a store gone dark",
                    })
                    dark_reported = True
        else:
            last_good = now.isoformat(timespec="minutes")
            dark_reported = False

        self._snapshots[store] = {
            "pending": pending if pending is not None else before_pending,
            "gate": gate if isinstance(gate, str) else before_gate,
            "duplicates": duplicates if isinstance(duplicates, int) and not isinstance(duplicates, bool) else before_dupes,
            "prices": prices or previous.get("prices", ""),
            "health": health,
            "last_good": last_good if isinstance(last_good, str) and last_good else "",
            "dark_reported": dark_reported,
            "last_seen": now.isoformat(timespec="minutes"),
        }
        self.save()
        return alerts

    def snapshot(self, store: str) -> dict:
        row = self._snapshots.get(store)
        return dict(row) if isinstance(row, dict) else {}
```


## file: wallet.py
```python
"""THE LEDGER — the wallet: every store's money rolled into one counted total.

One total, counted once and counted right; money in by today / this week /
this month / all time; sales and donations in separate columns, always;
fees printed next to net; pending payouts rolled in; owner-entered cash
positions in their own rows.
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


def _pending_by_store(stores_reg) -> dict[str, dict]:
    """Pending payouts as each store was last read — value, source, read time and its gate."""
    out: dict[str, dict] = {}
    if stores_reg is None:
        return out
    for row in stores_reg.rows():
        reading = row.get("reading") if isinstance(row.get("reading"), dict) else {}
        figures = reading.get("figures") if isinstance(reading.get("figures"), dict) else {}
        payouts = figures.get("payouts") if isinstance(figures.get("payouts"), dict) else {}
        gate = figures.get("payout_gate") if isinstance(figures.get("payout_gate"), dict) else {}
        value = payouts.get("value")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            out[row["name"]] = {
                "pending": round(float(value), 2),
                "source": payouts.get("source", "NOT READ"),
                "read_at": payouts.get("read_at", ""),
                "gate": gate.get("value", "NOT READ") if isinstance(gate, dict) else "NOT READ",
            }
    return out


def totals(book, period: str = "all time", today: datetime.date | None = None, stores_reg=None) -> dict:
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
    pending = _pending_by_store(stores_reg)
    for store, row in pending.items():
        line = lines.get(store)
        if line is None:
            if row["pending"] == 0.0:
                continue
            line = {
                "store": store,
                "sales": 0.0,
                "donations": 0.0,
                "fees": 0.0,
                "net": 0.0,
                "sales_count": 0,
                "donation_count": 0,
            }
            rows.append(line)
        line["pending"] = row["pending"]
    for line in rows:
        line.setdefault("pending", 0.0)
    rows.sort(key=lambda item: item["store"].lower())
    pending_rows = [
        {"store": store, **row}
        for store, row in sorted(pending.items(), key=lambda pair: pair[0].lower())
        if row["pending"] > 0.0 or any(line["store"] == store for line in rows)
    ]
    pending_payouts = round(sum(row["pending"] for row in pending.values()), 2)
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
        "pending_payouts": pending_payouts,
        "pending_rows": pending_rows,
        "cash": cash_rows,
        "cash_total": cash_total,
        "one_total": round(net + pending_payouts + cash_total, 2),
    }
```

## file: gumroad.py
```python
"""THE LEDGER HANDSHAKE — the Gumroad reader: read the owner's own Gumroad store.

Official road first: Gumroad's own API, used at ordinary rates. The key is
asked of the open Handshake vault for this one read and kept nowhere. Every
figure carries its source and the time it was read; a figure that could not
be read says NOT READ, never a guess. Any rate-limit answer stops the read
dead — no hammering, ever. The Ledger only reads: it places no orders, moves
no money, changes no listing.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

import book
import handshake_bridge
import stores

STORE = "Gumroad"
SOURCE = "Gumroad API"
API_ROOT = "https://api.gumroad.com/v2"
TIMEOUT = 20
MAX_PAGES = 100
PAYOUT_GATE_UNREAD = (
    "Gumroad's API publishes no payouts read — the balance and its gates live on the "
    "Gumroad dashboard, the owner's to read"
)


class ReadFailed(Exception):
    """Gumroad could not be reached at all."""


def _fetch(url: str, timeout: int = TIMEOUT) -> tuple[int, dict]:
    """One ordinary GET. Returns (status, body) — an error status is data, not an exception."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, _body(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _body(exc.read())
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ReadFailed(f"Gumroad could not be reached: {exc}") from exc


def _body(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _url(path: str, key: str, params: dict | None = None) -> str:
    query = {"access_token": key}
    if params:
        query.update(params)
    return f"{API_ROOT}/{path}?{urllib.parse.urlencode(query)}"


def _cents(value) -> float | None:
    """Gumroad speaks in cents; the Ledger counts dollars."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number / 100.0, 2)


def _figure(value, source: str, read_at: str) -> dict:
    return {"value": value, "source": source, "read_at": read_at}


def _not_read(read_at: str) -> dict:
    return _figure(stores.NOT_READ, SOURCE, read_at)


def _ask(fetch, url: str, reading: dict, what: str):
    """One read, with an unreachable Gumroad noted in plain words; None when it failed."""
    try:
        return fetch(url)
    except ReadFailed as exc:
        reading["notes"].append(f"{what} could not be read: {exc}")
        return None


def read(key: str, get=None, now=None) -> dict:
    """Read the Gumroad store with the owner's key.

    Returns the figures — each stamped with its source and read time — the
    sale rows to record, the store's health, and plain notes on anything
    Gumroad did not answer. A rate-limit answer raises stores.RateLimited and
    stops the read dead: nothing more is asked of Gumroad.
    """
    fetch = get or _fetch
    read_at = now or book.now_stamp()
    figures = {
        "listings": _not_read(read_at),
        "duplicates": _not_read(read_at),
        "traffic": _not_read(read_at),
        "sales": _not_read(read_at),
        "fees": _not_read(read_at),
        "net": _not_read(read_at),
        "payouts": _not_read(read_at),
        "payout_gate": _not_read(read_at),
    }
    reading = {
        "store": STORE,
        "source": SOURCE,
        "read_at": read_at,
        "figures": figures,
        "listings": [],
        "duplicates": [],
        "sales_rows": [],
        "health": None,
        "health_note": stores.NOT_READ,
        "notes": [],
    }

    # -- listings, with the duplicate-listing alarm ----------------------

    answer = _ask(fetch, _url("products", key), reading, "The listings read")
    if answer is not None:
        status, body = answer
        stores.check_rate_limit(STORE, status)
        if status == 200 and isinstance(body.get("products"), list):
            listings = []
            views: int | None = 0
            for product in body["products"]:
                if not isinstance(product, dict):
                    continue
                listings.append({
                    "name": str(product.get("name", "")).strip(),
                    "price": _cents(product.get("price")),
                })
                raw_views = product.get("views")
                if views is not None:
                    if isinstance(raw_views, (int, float)) and not isinstance(raw_views, bool):
                        views += int(raw_views)
                    else:
                        views = None
            reading["listings"] = listings
            figures["listings"] = _figure(len(listings), SOURCE, read_at)
            dupes = stores.duplicate_listings(listings)
            reading["duplicates"] = dupes
            figures["duplicates"] = _figure(len(dupes), SOURCE, read_at)
            if dupes:
                reading["notes"].append("Duplicate listings flagged: " + ", ".join(dupes))
            if views is not None:
                figures["traffic"] = _figure(views, SOURCE, read_at)
            else:
                reading["notes"].append("Gumroad gave no views for every listing — traffic is NOT READ.")
            priced = [item for item in listings if item["price"] is not None and item["price"] > 0]
            if priced:
                reading["health"] = True
                reading["health_note"] = f"{len(priced)} live listing(s) at a price — checkout readable on Gumroad"
            else:
                reading["health"] = False
                reading["health_note"] = (
                    "no live listing at a price — a store that cannot take money is flagged CANNOT SELL"
                )
        else:
            reading["notes"].append(
                f"Gumroad answered {status} to the listings read — listings are NOT READ."
            )

    # -- sales and fees, page by page, stopping dead on a rate limit -----

    sales_rows: list[dict] = []
    sales_total = 0.0
    fees_total = 0.0
    read_sales = False
    page_key = None
    pages = 0
    while pages < MAX_PAGES:
        pages += 1
        answer = _ask(fetch, _url("sales", key, {"page_key": page_key} if page_key else None),
                      reading, "The sales read")
        if answer is None:
            break
        status, body = answer
        stores.check_rate_limit(STORE, status)
        if status != 200 or not isinstance(body.get("sales"), list):
            reading["notes"].append(
                f"Gumroad answered {status} to the sales read — sales are NOT READ."
            )
            break
        read_sales = True
        for row in body["sales"]:
            if not isinstance(row, dict) or row.get("refunded"):
                continue
            amount = _cents(row.get("price"))
            if amount is None:
                continue
            fee = _cents(row.get("gumroad_fee")) or 0.0
            sales_total = round(sales_total + amount, 2)
            fees_total = round(fees_total + fee, 2)
            stamp = str(row.get("created_at", ""))[:16].replace("T", " ").strip()
            sales_rows.append({
                "item": str(row.get("product_name", "")).strip() or "(unnamed)",
                "amount": amount,
                "fees": fee,
                "net": round(amount - fee, 2),
                "read_at": stamp or read_at,
            })
        page_key = body.get("next_page_key")
        if not page_key:
            break
    if read_sales:
        figures["sales"] = _figure(sales_total, SOURCE, read_at)
        figures["fees"] = _figure(fees_total, SOURCE, read_at)
        figures["net"] = _figure(round(sales_total - fees_total, 2), SOURCE, read_at)
        reading["sales_rows"] = sales_rows

    # -- payouts, with their gates named in plain words ------------------

    answer = _ask(fetch, _url("payouts", key), reading, "The payouts read")
    if answer is not None:
        status, body = answer
        stores.check_rate_limit(STORE, status)
        if status == 200 and isinstance(body.get("payouts"), list):
            pending = 0.0
            gates: list[str] = []
            for row in body["payouts"]:
                if not isinstance(row, dict):
                    continue
                amount = _cents(row.get("amount"))
                if amount is None:
                    continue
                if str(row.get("status", "")).strip().lower() in ("paid", "completed", "sent"):
                    continue
                pending = round(pending + amount, 2)
                gate = str(row.get("gate", "")).strip()
                if gate:
                    gates.append(gate)
            figures["payouts"] = _figure(pending, SOURCE, read_at)
            figures["payout_gate"] = _figure(
                "; ".join(sorted(set(gates))) if gates else "no gate named — pending payouts stand open",
                SOURCE,
                read_at,
            )
        else:
            reading["notes"].append(
                f"Gumroad answered {status} to the payouts read — the balance and its gates are NOT READ here."
            )
            figures["payout_gate"] = _figure(PAYOUT_GATE_UNREAD, SOURCE, read_at)

    return reading


def refresh(vault_obj, stores_reg: stores.Stores, book_obj: book.Book, get=None, now=None) -> dict:
    """Ask the vault for the Gumroad key, read the store once, and put the figures in the Ledger."""
    key = handshake_bridge.key_for(vault_obj, STORE)
    reading = read(key, get=get, now=now)
    if stores_reg.get(STORE) is None:
        stores_reg.add(STORE)
    stores_reg.set_reading(STORE, {
        "read_at": reading["read_at"],
        "source": SOURCE,
        "figures": reading["figures"],
        "notes": reading["notes"],
    })
    if isinstance(reading["figures"]["listings"]["value"], int):
        stores_reg.set_listings(STORE, reading["listings"], SOURCE, reading["read_at"])
    if reading["health"] is not None:
        stores_reg.set_health(STORE, reading["health"], reading["health_note"], SOURCE, reading["read_at"])

    known = {
        (record["store"], record["item"], record["amount"], record["read_at"])
        for record in book_obj.records()
        if record["source"] == SOURCE
    }
    recorded = 0
    new_sales: list[dict] = []
    for row in reading["sales_rows"]:
        marker = (STORE, row["item"], row["amount"], row["read_at"])
        if marker in known:
            continue
        new_sales.append(book_obj.record(
            STORE, row["item"], row["amount"], row["fees"], kind="sale", source=SOURCE, read_at=row["read_at"]
        ))
        known.add(marker)
        recorded += 1
    return {"reading": reading, "recorded": recorded, "new_sales": new_sales}


def _money_text(value) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"${float(value):.2f}"
    return str(value)


def reading_lines(reading: dict) -> list[str]:
    """The reading in plain words: every figure with its source and the time it was read."""
    figures = reading.get("figures", {}) if isinstance(reading.get("figures"), dict) else {}

    def show(key: str, label: str, money: bool = True) -> str:
        figure = figures.get(key)
        if not isinstance(figure, dict):
            return f"{label}: {stores.NOT_READ}"
        value = figure.get("value")
        text = _money_text(value) if money else str(value)
        return f"{label}: {text}   [{figure.get('source', SOURCE)} · read {figure.get('read_at', stores.NOT_READ)}]"

    health = reading.get("health")
    health_text = stores.CAN_SELL if health is True else stores.CANNOT_SELL if health is False else stores.NOT_READ
    lines = [
        f"{STORE} — read at {reading.get('read_at', stores.NOT_READ)}, source {reading.get('source', SOURCE)}",
        show("listings", "Live listings", money=False),
        show("duplicates", "Duplicate listings flagged", money=False),
        show("traffic", "Traffic (views)", money=False),
        show("sales", "Sales"),
        show("fees", "Fees kept by Gumroad"),
        show("net", "Net"),
        show("payouts", "Pending payouts"),
        show("payout_gate", "Payout gate", money=False),
        f"Store health: {health_text} — {reading.get('health_note', stores.NOT_READ)}",
    ]
    for note in reading.get("notes", []):
        lines.append("Note: " + str(note))
    return lines
```


## file: tests/test_ebay.py
```python
"""Tests for the eBay reader — counted and reported, against a fake eBay.

Run:  python3 tests/test_ebay.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import book  # noqa: E402
import ebay  # noqa: E402
import handshake_bridge  # noqa: E402
import stores  # noqa: E402
import vault  # noqa: E402


class FakeEbay:
    """An eBay that answers what it is told, and remembers every question asked."""

    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, url: str):
        self.calls.append(url)
        for name, answer in self.answers.items():
            if name in url:
                return answer(url) if callable(answer) else answer
        return 404, {"errors": []}


ITEMS = (200, {
    "inventoryItems": [
        {"sku": "sku-1", "product": {"title": "Capacitor Kit"},
         "offers": [{"price": {"value": "10.00"}}], "views": 30},
        {"sku": "sku-2", "product": {"title": "Capacitor Kit"},
         "offers": [{"price": {"value": "10.00"}}], "views": 5},
    ],
})

ORDERS = (200, {
    "orders": [{
        "orderId": "1-1",
        "creationDate": "2026-12-29T08:30:00Z",
        "pricingSummary": {"totalMarketplaceFee": {"value": "1.30"}, "total": {"value": "10.00"}},
        "lineItems": [{"title": "Capacitor Kit", "lineItemCost": {"value": "10.00"}}],
    }],
})

EMPTY = {
    "inventory_item": (200, {"inventoryItems": []}),
    "fulfillment/v1/order": (200, {"orders": []}),
    "finances/v1/payout": (200, {"payouts": []}),
}


class EbayTests(unittest.TestCase):
    def test_full_reading_is_stamped_and_counted(self) -> None:
        fake = FakeEbay({"inventory_item": ITEMS, "fulfillment/v1/order": ORDERS, "finances/v1/payout": (404, {})})
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        figures = reading["figures"]
        self.assertEqual(figures["listings"]["value"], 2)
        self.assertEqual(figures["duplicates"]["value"], 1)
        self.assertEqual(reading["duplicates"], ["capacitor kit"])
        self.assertEqual(figures["traffic"]["value"], 35)
        self.assertEqual(figures["sales"]["value"], 10.0)
        self.assertEqual(figures["fees"]["value"], 1.3)
        self.assertEqual(figures["net"]["value"], 8.7)
        self.assertEqual(figures["payouts"]["value"], stores.NOT_READ)
        self.assertIn("Seller Hub", figures["payout_gate"]["value"])
        self.assertIs(reading["health"], True)
        self.assertEqual(len(reading["sales_rows"]), 1)
        self.assertEqual(reading["sales_rows"][0]["read_at"], "2026-12-29 08:30")
        for figure in figures.values():
            self.assertEqual(figure["source"], ebay.SOURCE)
            self.assertEqual(figure["read_at"], "2026-12-29 09:46")
        self.assertEqual(len(fake.calls), 3)

    def test_store_that_cannot_sell_is_flagged(self) -> None:
        fake = FakeEbay(EMPTY)
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertIs(reading["health"], False)
        self.assertIn("CANNOT SELL", reading["health_note"])
        self.assertEqual(reading["figures"]["listings"]["value"], 0)
        self.assertEqual(reading["figures"]["sales"]["value"], 0.0)
        self.assertEqual(reading["figures"]["payouts"]["value"], 0.0)
        self.assertIn("no gate named", reading["figures"]["payout_gate"]["value"])

    def test_pending_payout_gate_named(self) -> None:
        fake = FakeEbay({
            "inventory_item": ITEMS,
            "fulfillment/v1/order": ORDERS,
            "finances/v1/payout": (200, {"payouts": [
                {"amount": {"value": "25.00"}, "payoutStatus": "PENDING"},
                {"amount": {"value": "10.00"}, "payoutStatus": "SUCCEEDED"},
            ]}),
        })
        reading = ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertEqual(reading["figures"]["payouts"]["value"], 25.0)
        self.assertIn("payout status PENDING", reading["figures"]["payout_gate"]["value"])

    def test_unread_figures_say_not_read(self) -> None:
        fake = FakeEbay({
            "inventory_item": (403, {"errors": []}),
            "fulfillment/v1/order": (403, {"errors": []}),
            "finances/v1/payout": (403, {"errors": []}),
        })
        reading = ebay.read("bad-token", get=fake, now="2026-12-29 09:46")
        for key in ("listings", "duplicates", "traffic", "sales", "fees", "net", "payouts"):
            self.assertEqual(reading["figures"][key]["value"], stores.NOT_READ)
        self.assertIsNone(reading["health"])
        self.assertTrue(any("403" in note for note in reading["notes"]))
        lines = "\n".join(ebay.reading_lines(reading))
        self.assertIn("NOT READ", lines)
        self.assertIn("eBay API · read 2026-12-29 09:46", lines)

    def test_rate_limit_stops_dead(self) -> None:
        fake = FakeEbay({"inventory_item": (429, {"errors": []})})
        with self.assertRaises(stores.RateLimited):
            ebay.read("ebay-token", get=fake, now="2026-12-29 09:46")
        self.assertEqual(len(fake.calls), 1)

    def test_refresh_asks_the_vault_and_keeps_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v = vault.Vault(os.path.join(tmp, "handshake.vault"))
            v.create("master-password-1")
            with self.assertRaises(handshake_bridge.KeyUnavailable):
                ebay.refresh(v, stores.Stores(os.path.join(tmp, "s.json")), book.Book(), get=FakeEbay(EMPTY))
            entry = vault.blank_entry()
            entry.update({"site": "eBay", "username": "aarpotech1", "password": "ebay-token-1"})
            v.add_entry(entry)

            registry = stores.Stores(os.path.join(tmp, "s.json"))
            ledger = book.Book()
            fake = FakeEbay({"inventory_item": ITEMS, "fulfillment/v1/order": ORDERS, "finances/v1/payout": (404, {})})
            result = ebay.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:46")
            self.assertEqual(result["recorded"], 1)
            self.assertEqual(len(result["new_sales"]), 1)
            self.assertEqual(ledger.records()[0]["store"], "eBay")
            self.assertEqual(ledger.records()[0]["source"], ebay.SOURCE)
            self.assertEqual(stores.flag_of(registry.get("eBay")), stores.CAN_SELL)
            self.assertEqual(registry.get("eBay")["reading"]["read_at"], "2026-12-29 09:46")
            for record in ledger.records():
                self.assertNotIn("ebay-token-1", str(record))
            with open(registry.path, "r", encoding="utf-8") as handle:
                self.assertNotIn("ebay-token-1", handle.read())
            again = ebay.refresh(v, registry, ledger, get=fake, now="2026-12-29 09:50")
            self.assertEqual(again["recorded"], 0)
            self.assertEqual(len(ledger.records()), 1)


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(EbayTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — eBay reader tests: {total} run, {passed} passed, "
        f"{failed} failed, {errors} errors."
    )
    sys.exit(0 if result.wasSuccessful() else 1)
```

## file: tests/test_watch.py
```python
"""Tests for the Watch and the wallet's pending payouts — counted and reported.

Run:  python3 tests/test_watch.py
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import book  # noqa: E402
import stores  # noqa: E402
import wallet  # noqa: E402
import watch  # noqa: E402

DAY = datetime.date(2026, 12, 29)
STAMP = "2026-12-29 09:46"


def reading(health=True, pending=0.0, gate="no gate named — pending payouts stand open",
            duplicates=0, listings=None):
    return {
        "store": "Gumroad",
        "source": "Gumroad API",
        "read_at": STAMP,
        "figures": {
            "payouts": {"value": pending, "source": "Gumroad API", "read_at": STAMP},
            "payout_gate": {"value": gate, "source": "Gumroad API", "read_at": STAMP},
            "duplicates": {"value": duplicates, "source": "Gumroad API", "read_at": STAMP},
        },
        "listings": listings if listings is not None else [{"name": "Total Defrag (PDF)", "price": 5.0}],
        "health": health,
        "health_note": "checkout readable" if health else ("not read" if health is None else "cannot sell"),
        "notes": [],
    }


class WatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "ledger.watch.json")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_schedule_defaults_to_0846_and_fires_once_a_day(self) -> None:
        w = watch.Watch(self.path)
        self.assertEqual(w.sweep_at, "08:46")
        self.assertEqual(w.dark_after_hours, 24)
        morning = datetime.datetime(2026, 12, 29, 8, 46)
        self.assertFalse(w.due(datetime.datetime(2026, 12, 29, 8, 45)))
        self.assertTrue(w.due(morning))
        w.mark_swept(morning)
        self.assertFalse(w.due(datetime.datetime(2026, 12, 29, 9, 0)))
        self.assertTrue(w.due(datetime.datetime(2026, 12, 30, 8, 46)))

    def test_owner_sets_the_schedule_and_the_dark_span(self) -> None:
        w = watch.Watch(self.path)
        w.set_sweep_at("07:30")
        w.set_dark_after_hours("12")
        again = watch.Watch(self.path)
        self.assertEqual(again.sweep_at, "07:30")
        self.assertEqual(again.dark_after_hours, 12)
        with self.assertRaises(ValueError):
            w.set_sweep_at("25:99")
        with self.assertRaises(ValueError):
            w.set_sweep_at("morning")
        with self.assertRaises(ValueError):
            w.set_dark_after_hours("0")
        with self.assertRaises(ValueError):
            w.set_dark_after_hours("many")

    def test_reports_on_change_only(self) -> None:
        w = watch.Watch(self.path)
        now = datetime.datetime(2026, 12, 29, 9, 46)
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])

        gate_alerts = w.observe("Gumroad", reading(pending=5.0, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in gate_alerts], ["gate changed"])

        landed = w.observe("Gumroad", reading(pending=0.0, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in landed], ["payout landed"])
        self.assertIn("$5.00", landed[0]["message"])

        dupes = w.observe("Gumroad", reading(duplicates=2, gate="hold — tax form outstanding"), now=now)
        self.assertEqual([a["kind"] for a in dupes], ["duplicate listing"])

        moved = w.observe(
            "Gumroad",
            reading(duplicates=2, gate="hold — tax form outstanding", listings=[{"name": "Total Defrag (PDF)", "price": 7.0}]),
            now=now,
        )
        self.assertEqual([a["kind"] for a in moved], ["price changed"])

    def test_store_dark_after_the_span_once(self) -> None:
        w = watch.Watch(self.path)
        w.set_dark_after_hours("12")
        now = datetime.datetime(2026, 12, 29, 9, 46)
        self.assertEqual(w.observe("Gumroad", reading(), now=now), [])
        dark = w.observe("Gumroad", reading(health=None), now=now + datetime.timedelta(hours=13))
        self.assertEqual([a["kind"] for a in dark], ["store dark"])
        again = w.observe("Gumroad", reading(health=None), now=now + datetime.timedelta(hours=14))
        self.assertEqual(again, [])
        back = w.observe("Gumroad", reading(), now=now + datetime.timedelta(hours=15))
        self.assertEqual(back, [])

    def test_wallet_rolls_pending_payouts_into_one_total(self) -> None:
        registry = stores.Stores(os.path.join(self._tmp.name, "ledger.stores.json"))
        registry.add("Gumroad")
        registry.set_reading("Gumroad", {
            "read_at": STAMP,
            "source": "Gumroad API",
            "figures": {
                "payouts": {"value": 12.5, "source": "Gumroad API", "read_at": STAMP},
                "payout_gate": {"value": "hold — tax form outstanding", "source": "Gumroad API", "read_at": STAMP},
            },
            "notes": [],
        })
        ledger = book.Book()
        ledger.record("Gumroad", "Total Defrag (PDF)", 5.0, 0.5, kind="sale", read_at="2026-12-29 09:00")
        ledger.cash_position("Cash App", 100.0, read_at="2026-12-29 11:00")

        without = wallet.totals(ledger, "all time", today=DAY)
        self.assertEqual(without["pending_payouts"], 0.0)
        self.assertEqual(without["one_total"], 104.5)

        data = wallet.totals(ledger, "all time", today=DAY, stores_reg=registry)
        self.assertEqual(data["pending_payouts"], 12.5)
        self.assertEqual(data["net"], 4.5)
        self.assertEqual(data["one_total"], 117.0)
        line = [item for item in data["lines"] if item["store"] == "Gumroad"][0]
        self.assertEqual(line["pending"], 12.5)
        row = data["pending_rows"][0]
        self.assertEqual(row["source"], "Gumroad API")
        self.assertEqual(row["read_at"], STAMP)
        self.assertEqual(row["gate"], "hold — tax form outstanding")


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(WatchTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = result.testsRun
    failed = len(result.failures)
    errors = len(result.errors)
    passed = total - failed - errors
    print(
        f"\nTHE LEDGER HANDSHAKE — Watch and wallet tests: {total} run, {passed} passed, "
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
import ebay
import gumroad
import handshake_bridge
import health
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
            self.bell.sale(name, sale["item"], sale["amount"], first)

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
        self._refresh_watch_label()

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
