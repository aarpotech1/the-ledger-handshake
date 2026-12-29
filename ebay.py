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
