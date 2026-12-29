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
