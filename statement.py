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
