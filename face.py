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
