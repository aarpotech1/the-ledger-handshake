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
