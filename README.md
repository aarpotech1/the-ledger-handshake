# THE LEDGER HANDSHAKE

**By AARPOTECH 1** — Captain Rick's store monitor, wallet and house vault in one program. The merge of The Ledger and The Handshake.

One line: *Every store on one page, every dollar counted, zero counted as zero — and every key kept.*

## What it does
- **The Ledger** — watches every store you put in it: listings (with the duplicate-listing alarm), traffic, sales, fees shown plain, payouts and their gates named in plain words, store health (a store that cannot take money is flagged CANNOT SELL, never silently counted). And it is the wallet: every store's money rolled into one total, money in by today / this week / this month / all time, **sales and donations in separate columns, always**, owner-entered cash in its own labeled rows. Every figure prints its source and the time it was read; anything not read says NOT READ.
- **The Handshake** — the vault (AES-256-GCM, master password derived in memory only and never stored, on-device), the Verifier's second gate (security question, one-time code list, or local confirm code, stored hashed inside the encrypted vault), and the Health Check (stale-key alarm, test-opening due list, Account Map).
- **One handshake between them** — the Ledger holds no passwords of its own: it asks the open vault for the key it needs, uses it, and keeps nothing.

## Status
THE GUMROAD READER HAS LANDED — the Handshake's vault and verifier carried in with their counted tests; the merged window (`face.py`), the ledger book, wallet, stores, bell, Health Check and the handshake bridge built for the merge; and the Gumroad reader now reads the owner's own Gumroad through the open vault's key. Put a Gumroad entry in the Vault tab with the API access token as its password, then press **Read Gumroad** on the Stores tab. The eBay reader joins next; the roadmap at the bottom of the chat carries the steps.

To run: `pip install -r requirements.txt`, then `python3 face.py`. Tests: `python3 tests/test_vault.py`, `python3 tests/test_verifier.py`, `python3 tests/test_book.py`, `python3 tests/test_gumroad.py`.

## Files
- `face.py` — the one window: ON/OFF switch, Wallet, Stores, Vault, Health
- `vault.py`, `verifier.py` — carried from The Handshake, engine unchanged
- `handshake_bridge.py` — the Ledger asks the open vault for a key and keeps nothing
- `book.py`, `wallet.py`, `stores.py`, `bell.py` — the Ledger: records, money screen, stores and health, alerts and sounds
- `gumroad.py` — the Gumroad reader: listings with the duplicate alarm, traffic, sales, fees, payouts and their gates, store health; the key comes from the open vault and is kept nowhere
- `health.py` — the Health Check: stale-key alarm and Account Map
- `tests/` — the counted tests

## House law carried in this repo
Master ON/OFF switch on the face · readable source · FCC NOTICE — RECEIVE-ONLY SOFTWARE in the paperwork (`FCC-NOTICE.txt`) · share-cookie with `COOKIE-CONSENT.txt` (an invitation, never data — no figure or key ever travels) · every maker thanked in `CREDITS.txt` · written for AI and human learning, to harm neither. The Ledger only reads the owner's own stores; it places no orders, moves no money, changes no listing. The vault opens only on the owner's own word.
