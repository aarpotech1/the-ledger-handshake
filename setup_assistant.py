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
