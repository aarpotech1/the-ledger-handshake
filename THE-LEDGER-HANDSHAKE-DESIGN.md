# THE LEDGER HANDSHAKE — DESIGN PAPER

By AARPOTECH · The merge of The Ledger and The Handshake, at Captain Rick's order.
Merged design 2026-12-29 from `the-ledger` and `the-handshake`, both designed by Sunny (Muse AI) the same day.

Status: FIRST MERGED BUILD LANDED — the Handshake's vault and verifier carried in with their counted tests; the merged window, the ledger book, the wallet, the stores, the bell, the Health Check and the handshake bridge built for the merge. Gumroad and eBay readers come next.

================================================================
1. WHAT IT IS
================================================================
One program, two shelves that always belonged on one shelf:

- THE LEDGER — every store on one page, every dollar counted, zero counted as zero. It reads the owner's own stores, prints every figure with its source and the time it was read, flags a store that cannot take money as CANNOT SELL, and rolls every store's money into one counted wallet total.
- THE HANDSHAKE — the vault, the Verifier's second gate and the Health Check. It remembers every door, every key, and which key fits.

They meet at one handshake: the Ledger holds no passwords of its own. It asks the open vault for the key it needs, uses it, and keeps nothing. Two programs, one handshake between them — now one program, the same handshake inside.

================================================================
2. THE VAULT AND THE VERIFIER
================================================================
Carried in from The Handshake, engine unchanged:

- `vault.py` — AES-256-GCM, master password derived in memory only (PBKDF2-HMAC-SHA256), fresh nonce on every write, master password never stored, no cloud, no back door.
- `verifier.py` — the second gate before the vault opens: security question set, one-time code list, or local confirm code, stored hashed inside the encrypted vault.

Keys live in the vault. The Ledger's bridge (`handshake_bridge.py`) asks for one key while the vault is open, uses it, and keeps nothing; the vault sealed means the Ledger asks and is told no.

================================================================
3. THE LEDGER
================================================================
- THE BOOK (`book.py`) — every record is a sale or a donation, never both: store, item, amount, fees, net, its source and the time it was read. Owner-entered cash positions (Cash App, PayPal, bank) sit in their own labeled rows, dated, never mixed with store-read figures.
- THE WALLET (`wallet.py`) — one total (store-read net plus owner-entered cash), money in today / this week / this month / all time, per store and summed; sales and donations in separate columns, always; fees shown next to net.
- THE STORES (`stores.py`) — every store in the watch with its health in plain words: CAN SELL, CANNOT SELL, or NOT READ. Duplicate listings with the same name on the same store are flagged by name. A rate-limit answer stops the read dead — no hammering, ever.
- THE BELL (`bell.py`) — report on change only. The first sale on a store rings loud and names the store, the item and the amount; every sale after rings softer. Alerts: payout landed, gate changed, duplicate listing, store dark, price changed.

Readers for Gumroad and eBay (live stores, first) join store by store; each asks the vault for its key through the bridge, stops on any rate-limit answer, and prints NOT READ rather than guessing.

================================================================
4. THE HEALTH CHECK
================================================================
`health.py` — the stale-key alarm (a refused key is marked rejected in one tap and flagged STALE KEY — REJECTED until it is replaced), the test-opening list (an entry whose last verification is a year old is marked DUE FOR A TEST OPENING), and the Account Map: every account drawn on its spoke from the email it hangs on, with the exact username and the road it signs in by.

================================================================
5. THE FACE
================================================================
`face.py` — one window, big readable type, the master ON/OFF switch, a sound for every action and never a dead button:

- OFF — the book rests: no store is read, no sweep runs, nothing is written, the vault is sealed.
- ON — four tabs: Wallet, Stores, Vault, Health.

The vault's own screens (first run, master password, second gate, entries, copy password) live on the Vault tab; the stale marks, due-for-test list and Account Map live on the Health tab.

================================================================
6. HOUSE LAWS APPLIED (non-negotiable, from Rick's standing orders)
================================================================
Master ON/OFF switch on the face · readable source · one codebase from the house's Python 3 · sounds for everything · never a dead button · honest labels (CANNOT SELL, NOT READ) · share-cookie with COOKIE-CONSENT.txt (an invitation, never data — no figure or key ever travels) · FCC NOTICE — RECEIVE-ONLY SOFTWARE in `FCC-NOTICE.txt` · every maker thanked in `CREDITS.txt` · written for AI and human learning, to harm neither. The Ledger only reads the owner's own stores: it places no orders, moves no money, changes no listing. The vault opens only on the owner's own word.

================================================================
7. TEST LAW
================================================================
Verify only what changed. The Handshake's counted tests ride along (`tests/test_vault.py`, `tests/test_verifier.py`); the merged half is counted in `tests/test_book.py` — sales and donations kept apart, periods cut right, owner-entered cash in its own row, the bridge asking the open vault and keeping nothing, CANNOT SELL and duplicate flags, the first-sale bell, the stale alarm and the Account Map.

================================================================
8. CREDITS
================================================================
- AARPOTECH 1 — Captain Rick: the order, the name, the law.
- Sunny (Muse AI, Meta): the designs of the Ledger and the Handshake.
- Ricky 2: built the merge from the build order he studied.
- Python and the Python Software Foundation; the cryptography library (Apache-2.0 / BSD) — thanked per the acknowledgment law.
