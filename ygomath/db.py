"""YGOMath's database: data/ygomath.db (SQLite). The schema lives here, in code.

Tables: batches (what was bought), sessions (one rip each: format, settings, the prediction and the FEES SNAPSHOT
it started with), events (what happened live, in order), prices (every price ever fetched or typed, stored on
change), settings (key -> JSON), pull_overrides (the user's own pull rates per set).

Rules kept here:
  - Money is whole cents (INTEGER) everywhere. No money maths happens in this file: it stores and returns.
  - Every connection is in autocommit mode and every change runs inside tx(con): an explicit BEGIN IMMEDIATE ...
    COMMIT, rolled back on any error. Python's sqlite3 opens no transaction before CREATE / ALTER by itself, and
    a half-applied migration would brick start-up.
  - init() is safe to run twice, also at the same moment from two programs: the version is read again inside the
    write lock. The server still takes its port BEFORE calling init(), so a second copy never gets this far.
  - Times are UTC, written 2026-12-03T18:30:00Z.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import paths

SCHEMA_VERSION = 3
KINDS = ("box", "case", "pack", "tin", "other")

MIGRATIONS = {
    1: """
    CREATE TABLE batches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        set_code TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        packs_per_unit INTEGER NOT NULL,
        price_paid_cents INTEGER NOT NULL,
        tax_paid_cents INTEGER NOT NULL DEFAULT 0,
        shipping_in_cents INTEGER NOT NULL DEFAULT 0,
        packs_adjust INTEGER NOT NULL DEFAULT 0,
        created TEXT NOT NULL,
        archived TEXT
    );
    CREATE TABLE sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        batch_id INTEGER NOT NULL REFERENCES batches(id),
        format TEXT NOT NULL,
        params TEXT NOT NULL,
        prediction TEXT NOT NULL,
        fees TEXT NOT NULL,
        batch TEXT NOT NULL,
        cost_per_pack_cents INTEGER NOT NULL,
        started TEXT NOT NULL,
        ended TEXT,
        next_seq INTEGER NOT NULL DEFAULT 1,
        rev INTEGER NOT NULL DEFAULT 1,
        packs_used INTEGER NOT NULL DEFAULT 0,
        summary TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX sessions_batch ON sessions(batch_id);
    CREATE TABLE events (
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        seq INTEGER NOT NULL,
        json TEXT NOT NULL,
        at TEXT NOT NULL,
        PRIMARY KEY (session_id, seq)
    );
    CREATE TABLE prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        set_code TEXT NOT NULL,
        source TEXT NOT NULL,
        kind TEXT NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        sub_type TEXT NOT NULL DEFAULT '',
        number TEXT NOT NULL DEFAULT '',
        rarity TEXT NOT NULL DEFAULT '',
        product_id INTEGER,
        market_cents INTEGER,
        low_cents INTEGER,
        presale INTEGER NOT NULL DEFAULT 0,
        taken_at TEXT NOT NULL,
        seen_at TEXT NOT NULL,
        data_from TEXT
    );
    CREATE INDEX prices_key ON prices(set_code, source, kind, name, sub_type, number, id);
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        json TEXT NOT NULL
    );
    CREATE TABLE pull_overrides (
        code TEXT PRIMARY KEY,
        json TEXT NOT NULL,
        updated TEXT NOT NULL
    );
    """,
    # 2026-12-04: the Pulls tab, cards already ripped and how many of each
    2: """
    CREATE TABLE pulls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        set_code TEXT NOT NULL,
        number TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL,
        rarity TEXT NOT NULL DEFAULT '',
        bulk INTEGER NOT NULL DEFAULT 0,
        qty INTEGER NOT NULL,
        own_price_cents INTEGER,
        price_seen_cents INTEGER,
        added TEXT NOT NULL,
        updated TEXT NOT NULL
    );
    CREATE UNIQUE INDEX pulls_card ON pulls (set_code, number, rarity, name, bulk);
    """,
    # 2026-12-04: pulled cards you sold (the money is a snapshot at the time of the sale)
    3: """
    CREATE TABLE pull_sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        set_code TEXT NOT NULL,
        number TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL,
        rarity TEXT NOT NULL DEFAULT '',
        bulk INTEGER NOT NULL DEFAULT 0,
        qty INTEGER NOT NULL,
        price_cents INTEGER NOT NULL,
        whatnot INTEGER NOT NULL,
        fees_cents INTEGER NOT NULL,
        shipping_cents INTEGER NOT NULL,
        net_cents INTEGER NOT NULL,
        sold_at TEXT NOT NULL
    );
    CREATE INDEX pull_sales_set ON pull_sales (set_code, sold_at);
    """,
}


def now_iso(dt=None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(text):
    """ISO text ('Z' allowed, with or without zone) -> aware datetime, or None."""
    if not text or not isinstance(text, str):
        return None
    t = text.strip().replace("Z", "+00:00")
    if len(t) == 10:
        t += "T00:00:00+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def connect(data_dir=None) -> sqlite3.Connection:
    """Open the database (no schema changes: init() does those). One connection per thread / request."""
    con = sqlite3.connect(paths.db_path(data_dir), timeout=30, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 30000")
    return con


@contextmanager
def tx(con):
    """One all-or-nothing change."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def _statements(script):
    return [s.strip() for s in script.split(";") if s.strip()]


def init(data_dir=None) -> int:
    """Create or upgrade the tables. Returns the schema version. Safe to call again."""
    con = connect(data_dir)
    try:
        try:
            con.execute("PRAGMA journal_mode = WAL")
        except sqlite3.Error:
            pass                                    # WAL is a nicety (PC and phone reading while one writes)
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("This data folder was made by a newer YGOMath (data version %d, this program knows %d). "
                               "Update the program instead of opening it with this one." % (version, SCHEMA_VERSION))
        while version < SCHEMA_VERSION:
            with tx(con):
                version = con.execute("PRAGMA user_version").fetchone()[0]   # again, now holding the write lock
                if version >= SCHEMA_VERSION:
                    break
                for stmt in _statements(MIGRATIONS[version + 1]):
                    con.execute(stmt)
                con.execute("PRAGMA user_version = %d" % (version + 1))
                version += 1
        return version
    finally:
        con.close()


# ---------------------------------------------------------------------------------------------
# settings
# ---------------------------------------------------------------------------------------------
def get_setting(con, key, default=None):
    row = con.execute("SELECT json FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row[0])
    except ValueError:
        return default


def set_setting(con, key, value):
    """Call inside tx(con)."""
    con.execute("INSERT INTO settings (key, json) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET json = excluded.json",
                (key, json.dumps(value)))


# ---------------------------------------------------------------------------------------------
# pulls (the Pulls tab)
# ---------------------------------------------------------------------------------------------
MAX_PULL_QTY = 100_000


def list_pulls(con):
    return [dict(r) for r in con.execute("SELECT * FROM pulls ORDER BY set_code, bulk, updated DESC, id DESC")]


def get_pull(con, pull_id):
    r = con.execute("SELECT * FROM pulls WHERE id = ?", (pull_id,)).fetchone()
    return dict(r) if r else None


def add_pull(con, set_code, number, name, rarity, qty, bulk=False, own_price_cents=None, price_seen_cents=None):
    """Add qty of a card (the same card again adds to its count). Call inside tx(con). Returns the row id."""
    now = now_iso()
    row = con.execute("SELECT id, qty FROM pulls WHERE set_code = ? AND number = ? AND rarity = ? AND name = ? "
                      "AND bulk = ?", (set_code, number, rarity, name, int(bool(bulk)))).fetchone()
    if row:
        con.execute("UPDATE pulls SET qty = ?, updated = ?, price_seen_cents = COALESCE(?, price_seen_cents), "
                    "own_price_cents = COALESCE(?, own_price_cents) WHERE id = ?",
                    (min(MAX_PULL_QTY, row["qty"] + qty), now, price_seen_cents, own_price_cents, row["id"]))
        return row["id"]
    cur = con.execute("INSERT INTO pulls (set_code, number, name, rarity, bulk, qty, own_price_cents, price_seen_cents, "
                      "added, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (set_code, number, name, rarity, int(bool(bulk)), min(MAX_PULL_QTY, qty), own_price_cents,
                       price_seen_cents, now, now))
    return cur.lastrowid


def update_pull(con, pull_id, qty=None, own_price_cents=None, clear_own_price=False):
    """Call inside tx(con). qty 0 removes the card."""
    if qty == 0:
        con.execute("DELETE FROM pulls WHERE id = ?", (pull_id,))
        return
    if qty is not None:
        con.execute("UPDATE pulls SET qty = ?, updated = ? WHERE id = ?", (min(MAX_PULL_QTY, qty), now_iso(), pull_id))
    if own_price_cents is not None or clear_own_price:
        con.execute("UPDATE pulls SET own_price_cents = ?, updated = ? WHERE id = ?",
                    (None if clear_own_price else own_price_cents, now_iso(), pull_id))


def add_pull_sale(con, pull, sale, whatnot):
    """Call inside tx(con). Moves sale["qty"] copies of a pulled card to the sold list."""
    con.execute("INSERT INTO pull_sales (set_code, number, name, rarity, bulk, qty, price_cents, whatnot, fees_cents, "
                "shipping_cents, net_cents, sold_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (pull["set_code"], pull["number"], pull["name"], pull["rarity"], int(bool(pull["bulk"])), sale["qty"],
                 sale["price_cents"], int(bool(whatnot)), sale["fees_cents"], sale["shipping_cents"], sale["net_cents"],
                 now_iso()))
    left = pull["qty"] - sale["qty"]
    if left > 0:
        con.execute("UPDATE pulls SET qty = ?, updated = ? WHERE id = ?", (left, now_iso(), pull["id"]))
    else:
        con.execute("DELETE FROM pulls WHERE id = ?", (pull["id"],))


def list_pull_sales(con, limit=None):
    q = "SELECT * FROM pull_sales ORDER BY sold_at DESC, id DESC" + (" LIMIT %d" % int(limit) if limit else "")
    return [dict(r) for r in con.execute(q)]


def get_pull_sale(con, sale_id):
    r = con.execute("SELECT * FROM pull_sales WHERE id = ?", (sale_id,)).fetchone()
    return dict(r) if r else None


def undo_pull_sale(con, sale):
    """Call inside tx(con). The sold copies go back to the cards you hold."""
    con.execute("DELETE FROM pull_sales WHERE id = ?", (sale["id"],))
    add_pull(con, sale["set_code"], sale["number"], sale["name"], sale["rarity"], sale["qty"], bulk=bool(sale["bulk"]))


def clear_pull_sales(con, set_code=None):
    """Call inside tx(con)."""
    if set_code:
        con.execute("DELETE FROM pull_sales WHERE set_code = ?", (set_code,))
    else:
        con.execute("DELETE FROM pull_sales")


def clear_pulls(con, set_code=None):
    """Call inside tx(con). Every card, or one set's."""
    if set_code:
        con.execute("DELETE FROM pulls WHERE set_code = ?", (set_code,))
    else:
        con.execute("DELETE FROM pulls")


# ---------------------------------------------------------------------------------------------
# batches
# ---------------------------------------------------------------------------------------------
BATCH_FIELDS = ("name", "set_code", "kind", "quantity", "packs_per_unit", "price_paid_cents", "tax_paid_cents",
                "shipping_in_cents")


def add_batch(con, fields, now=None) -> int:
    with tx(con):
        cur = con.execute(
            "INSERT INTO batches (%s, created) VALUES (%s, ?)" % (", ".join(BATCH_FIELDS), ", ".join("?" * len(BATCH_FIELDS))),
            [fields[k] for k in BATCH_FIELDS] + [now or now_iso()])
        return cur.lastrowid


def update_batch(con, batch_id, fields) -> bool:
    """fields: any of BATCH_FIELDS plus packs_adjust. False when there is no such batch."""
    keys = [k for k in fields if k in BATCH_FIELDS or k == "packs_adjust"]
    if not keys:
        return get_batch(con, batch_id) is not None
    with tx(con):
        cur = con.execute("UPDATE batches SET %s WHERE id = ?" % ", ".join("%s = ?" % k for k in keys),
                          [fields[k] for k in keys] + [batch_id])
        return cur.rowcount > 0


def archive_batch(con, batch_id, now=None) -> bool:
    """Hide a batch from the inventory. Nothing is deleted: its sessions and history stay."""
    with tx(con):
        cur = con.execute("UPDATE batches SET archived = COALESCE(archived, ?) WHERE id = ?", (now or now_iso(), batch_id))
        return cur.rowcount > 0


def _batch(con, row):
    d = dict(row)
    d["packs_used"] = con.execute("SELECT COALESCE(SUM(packs_used), 0) FROM sessions WHERE batch_id = ?",
                                  (d["id"],)).fetchone()[0]
    return d


def get_batch(con, batch_id):
    row = con.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()
    return _batch(con, row) if row else None


def list_batches(con, include_archived=False):
    q = "SELECT * FROM batches" + ("" if include_archived else " WHERE archived IS NULL") + " ORDER BY id DESC"
    return [_batch(con, r) for r in con.execute(q).fetchall()]


# ---------------------------------------------------------------------------------------------
# sessions and their events
# ---------------------------------------------------------------------------------------------
def create_session(con, batch_id, fmt, params, prediction, fees, batch, cost_per_pack_cents, summary, now=None) -> int:
    with tx(con):
        cur = con.execute(
            "INSERT INTO sessions (batch_id, format, params, prediction, fees, batch, cost_per_pack_cents, started, summary) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, fmt, json.dumps(params), json.dumps(prediction), json.dumps(fees), json.dumps(batch),
             int(cost_per_pack_cents), now or now_iso(), json.dumps(summary)))
        return cur.lastrowid


def _session(row):
    d = dict(row)
    for k in ("params", "prediction", "fees", "batch", "summary"):
        try:
            d[k] = json.loads(d[k])
        except (TypeError, ValueError):
            d[k] = {}
    return d


def get_session(con, session_id):
    row = con.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return _session(row) if row else None


def list_sessions(con, batch_id=None, limit=500):
    where, args = "", []
    if batch_id is not None:
        where, args = " WHERE s.batch_id = ?", [batch_id]
    q = ("SELECT s.*, (SELECT COUNT(*) FROM events e WHERE e.session_id = s.id) AS event_count FROM sessions s"
         + where + " ORDER BY s.id DESC LIMIT ?")
    return [_session(r) for r in con.execute(q, args + [limit]).fetchall()]


def list_events(con, session_id):
    """[(seq, at, event dict)] in order."""
    out = []
    for r in con.execute("SELECT seq, at, json FROM events WHERE session_id = ? ORDER BY seq", (session_id,)):
        try:
            ev = json.loads(r["json"])
        except ValueError:
            continue
        out.append((r["seq"], r["at"], ev))
    return out


def add_event(con, session_id, event, summary, packs_used, now=None) -> int:
    """Store one event with the session's new running summary. Sequence numbers are never reused, so an undo on
    the PC can't make the phone's next event take the removed one's number."""
    with tx(con):
        row = con.execute("SELECT next_seq FROM sessions WHERE id = ?", (session_id,)).fetchone()
        seq = row["next_seq"]
        con.execute("INSERT INTO events (session_id, seq, json, at) VALUES (?, ?, ?, ?)",
                    (session_id, seq, json.dumps(event), now or now_iso()))
        con.execute("UPDATE sessions SET next_seq = ?, rev = rev + 1, summary = ?, packs_used = ? WHERE id = ?",
                    (seq + 1, json.dumps(summary), int(packs_used), session_id))
        return seq


def delete_event(con, session_id, seq, summary, packs_used) -> bool:
    with tx(con):
        cur = con.execute("DELETE FROM events WHERE session_id = ? AND seq = ?", (session_id, seq))
        if cur.rowcount == 0:
            return False
        con.execute("UPDATE sessions SET rev = rev + 1, summary = ?, packs_used = ? WHERE id = ?",
                    (json.dumps(summary), int(packs_used), session_id))
        return True


def end_session(con, session_id, ended=True, now=None) -> bool:
    """ended=False opens a session again (a mis-tap on End during a stream)."""
    with tx(con):
        if ended:
            cur = con.execute("UPDATE sessions SET ended = COALESCE(ended, ?), rev = rev + 1 WHERE id = ?",
                              (now or now_iso(), session_id))
        else:
            cur = con.execute("UPDATE sessions SET ended = NULL, rev = rev + 1 WHERE id = ?", (session_id,))
        return cur.rowcount > 0


def sale_prices(con, set_code=None):
    """Winning prices (cents) of every single-pack sale event, optionally for one set. For price tuning."""
    out = []
    q = ("SELECT e.json FROM events e JOIN sessions s ON s.id = e.session_id JOIN batches b ON b.id = s.batch_id"
         + (" WHERE b.set_code = ?" if set_code else "") + " ORDER BY e.session_id, e.seq")
    for r in con.execute(q, (set_code,) if set_code else ()):
        try:
            ev = json.loads(r[0])
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "sale" and ev.get("packs", 1) == 1 \
                and isinstance(ev.get("price_cents"), int):
            out.append(ev["price_cents"])
    return out


# ---------------------------------------------------------------------------------------------
# prices (stored on change; seen_at says when a price was last confirmed)
# ---------------------------------------------------------------------------------------------
PRICE_KEY = ("set_code", "source", "kind", "name", "sub_type", "number")


def put_price(con, row, now=None) -> bool:
    """Call inside tx(con). True when a new row was written (the price changed or is new)."""
    now = now or now_iso()
    key = [row.get(k) or "" for k in PRICE_KEY]
    last = con.execute("SELECT id, market_cents, low_cents, presale FROM prices WHERE set_code = ? AND source = ? "
                       "AND kind = ? AND name = ? AND sub_type = ? AND number = ? ORDER BY id DESC LIMIT 1", key).fetchone()
    presale = 1 if row.get("presale") else 0
    if last and last["market_cents"] == row.get("market_cents") and last["low_cents"] == row.get("low_cents") \
            and last["presale"] == presale:
        con.execute("UPDATE prices SET seen_at = ?, data_from = COALESCE(?, data_from) WHERE id = ?",
                    (now, row.get("data_from"), last["id"]))
        return False
    con.execute("INSERT INTO prices (set_code, source, kind, name, sub_type, number, rarity, product_id, market_cents, "
                "low_cents, presale, taken_at, seen_at, data_from) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                key + [row.get("rarity") or "", row.get("product_id"), row.get("market_cents"), row.get("low_cents"),
                       presale, now, now, row.get("data_from")])
    return True


def latest_prices(con, set_code=None, source=None, singles=None):
    """The newest row per product. singles: True = single cards only, False = sealed only, None = both."""
    where, args = ["1=1"], []
    if set_code is not None:
        where.append("set_code = ?")
        args.append(set_code)
    if source is not None:
        where.append("source = ?")
        args.append(source)
    if singles is True:
        where.append("kind = 'single'")
    elif singles is False:
        where.append("kind <> 'single'")
    q = ("SELECT p.* FROM prices p JOIN (SELECT MAX(id) AS id FROM prices WHERE " + " AND ".join(where) +
         " GROUP BY set_code, source, kind, name, sub_type, number) m ON m.id = p.id ORDER BY p.set_code, p.kind, p.name")
    return [dict(r) for r in con.execute(q, args).fetchall()]


def delete_prices(con, set_code, source, kind, name="") -> int:
    """Call inside tx(con). Used only for the user's own typed prices (source 'manual')."""
    return con.execute("DELETE FROM prices WHERE set_code = ? AND source = ? AND kind = ? AND name = ?",
                       (set_code, source, kind, name)).rowcount


# ---------------------------------------------------------------------------------------------
# pull-rate overrides
# ---------------------------------------------------------------------------------------------
def get_overrides(con) -> dict:
    out = {}
    for r in con.execute("SELECT code, json, updated FROM pull_overrides"):
        try:
            d = json.loads(r["json"])
        except ValueError:
            continue
        if isinstance(d, dict):
            d["_updated"] = r["updated"]
            out[r["code"]] = d
    return out


def set_override(con, code, value, now=None):
    with tx(con):
        con.execute("INSERT INTO pull_overrides (code, json, updated) VALUES (?, ?, ?) ON CONFLICT (code) DO UPDATE SET "
                    "json = excluded.json, updated = excluded.updated", (code, json.dumps(value), now or now_iso()))


def delete_override(con, code) -> bool:
    with tx(con):
        return con.execute("DELETE FROM pull_overrides WHERE code = ?", (code,)).rowcount > 0
