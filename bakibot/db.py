"""SQLite storage. The web dashboard can read the same database later."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL,
    name TEXT,
    income REAL NOT NULL,
    payday_day INTEGER NOT NULL,
    commitments REAL NOT NULL,
    commitment_items TEXT NOT NULL DEFAULT '{}',
    goal_name TEXT NOT NULL DEFAULT '',
    goal_target REAL NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    saving_aim REAL NOT NULL,
    fuel_weekly REAL NOT NULL,
    daily_aim REAL NOT NULL,
    floor REAL NOT NULL,
    lunch_time TEXT NOT NULL,
    dinner_time TEXT NOT NULL,
    recap_time TEXT NOT NULL,
    reminders TEXT NOT NULL DEFAULT '',
    reminder_labels TEXT NOT NULL DEFAULT '{}',
    paused INTEGER NOT NULL DEFAULT 0,
    plan_start TEXT,
    last_seen TEXT,
    first_day TEXT NOT NULL,
    last_closed TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS txns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    merchant TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL,
    file_uid TEXT,
    deleted INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS txns_user_day ON txns(tg_id, day);
CREATE TABLE IF NOT EXISTS incomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    amount REAL NOT NULL,
    kind TEXT NOT NULL,
    to_makan REAL NOT NULL DEFAULT 0,
    to_tabung REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tabung (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    amount REAL NOT NULL,
    reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS closures (
    tg_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    budget REAL NOT NULL,
    spent REAL NOT NULL,
    saved REAL NOT NULL,
    PRIMARY KEY (tg_id, day)
);
CREATE TABLE IF NOT EXISTS gengs (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS geng_members (
    code TEXT NOT NULL,
    tg_id INTEGER NOT NULL,
    joined_at TEXT NOT NULL,
    PRIMARY KEY (code, tg_id)
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    cycle_start TEXT NOT NULL,
    cycle_end TEXT NOT NULL,
    tabung REAL NOT NULL,
    goal_name TEXT NOT NULL DEFAULT '',
    goal_target REAL NOT NULL DEFAULT 0,
    achieved INTEGER,
    reason TEXT,
    note TEXT NOT NULL DEFAULT '',
    carry INTEGER,
    sent INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    answered_at TEXT,
    UNIQUE (tg_id, cycle_start)
);
CREATE TABLE IF NOT EXISTS simpanan (
    tg_id INTEGER NOT NULL,
    cycle_start TEXT NOT NULL,
    amount REAL NOT NULL,
    PRIMARY KEY (tg_id, cycle_start)
);
CREATE TABLE IF NOT EXISTS trash (
    tg_id INTEGER PRIMARY KEY,
    deleted_at TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    type TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}'
);
"""


@contextmanager
def connect(path: str | None = None) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init(path: str | None = None) -> None:
    with connect(path) as c:
        c.executescript(SCHEMA)
        cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
        for name, ddl in (("commitment_items", "TEXT NOT NULL DEFAULT '{}'"),
                          ("goal_name", "TEXT NOT NULL DEFAULT ''"),
                          ("goal_target", "REAL NOT NULL DEFAULT 0"),
                          ("is_demo", "INTEGER NOT NULL DEFAULT 0"),
                          ("reminders", "TEXT NOT NULL DEFAULT ''"),
                          ("reminder_labels", "TEXT NOT NULL DEFAULT '{}'"),
                          ("paused", "INTEGER NOT NULL DEFAULT 0"),
                          ("plan_start", "TEXT"),
                          ("last_seen", "TEXT")):
            if name not in cols:  # databases made before this column existed
                c.execute(f"ALTER TABLE users ADD COLUMN {name} {ddl}")
        old = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='geng'").fetchone()
        if old:  # one-circle-per-user table from an earlier version
            c.execute("INSERT OR IGNORE INTO gengs SELECT code, 'Geng Jimat', MIN(tg_id), MIN(joined_at)"
                      " FROM geng GROUP BY code")
            c.execute("INSERT OR IGNORE INTO geng_members SELECT code, tg_id, joined_at FROM geng")
            c.execute("DROP TABLE geng")
        remove_duplicate_gengs(c)


def remove_duplicate_gengs(c: sqlite3.Connection) -> int:
    """Clean up after a website bug: Create circle made the circle but showed an error, so people
    tapped again and got copies. A copy is a circle with the same name, by the same person, made
    within 10 minutes of an earlier one, with only its maker in it. The earliest one they're
    still in is kept."""
    rows = c.execute(
        "SELECT g.code, g.name, g.created_by, g.created_at FROM gengs g"
        " WHERE (SELECT COUNT(*) FROM geng_members m WHERE m.code=g.code) = 1"
        "   AND EXISTS (SELECT 1 FROM geng_members m WHERE m.code=g.code AND m.tg_id=g.created_by)"
        " ORDER BY g.created_by, g.name, g.created_at").fetchall()
    gone, first = [], {}
    for r in rows:
        key = (r["created_by"], r["name"])
        at = datetime.fromisoformat(r["created_at"])
        if key in first and (at - first[key]).total_seconds() <= 600:
            gone.append(r["code"])
        else:
            first[key] = at
    for code in gone:
        c.execute("DELETE FROM geng_members WHERE code=?", (code,))
        c.execute("DELETE FROM gengs WHERE code=?", (code,))
    return len(gone)


def now() -> datetime:
    return datetime.now(config.TZ)


def today() -> date:
    return now().date()


# Users ----------------------------------------------------------------------

USER_FIELDS = (
    "chat_id", "name", "income", "payday_day", "commitments", "commitment_items", "goal_name", "goal_target", "is_demo", "saving_aim",
    "fuel_weekly", "daily_aim", "floor", "lunch_time", "dinner_time",
    "recap_time", "reminders", "reminder_labels", "paused", "plan_start", "last_seen", "first_day", "last_closed",
)

MAX_REMINDERS = 8


def meal_reminders(user) -> list[str]:
    """Times ("HH:MM", sorted) when the bot asks "Dah makan?". Empty column = lunch and dinner."""
    raw = user["reminders"] if "reminders" in user.keys() else ""
    if not raw:
        return sorted({user["lunch_time"], user["dinner_time"]})
    return sorted(set(json.loads(raw)))


MAX_LABEL = 24


def reminder_labels(user) -> dict[str, str]:
    """{"HH:MM": "their own name for it"}, for the reminders they named."""
    try:
        raw = json.loads(user["reminder_labels"] or "{}") if "reminder_labels" in user.keys() else {}
    except ValueError:
        return {}
    times = set(meal_reminders(user))
    return {t: str(v) for t, v in raw.items() if t in times and v} if isinstance(raw, dict) else {}


def get_user(c: sqlite3.Connection, tg_id: int) -> sqlite3.Row | None:
    return c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()


def all_users(c: sqlite3.Connection) -> list[sqlite3.Row]:
    """Real chats only; demo friends (negative ids) never get messages."""
    return c.execute("SELECT * FROM users WHERE tg_id > 0").fetchall()


def save_user(c: sqlite3.Connection, tg_id: int, **fields) -> None:
    unknown = set(fields) - set(USER_FIELDS)
    if unknown:
        raise ValueError(f"Unknown user fields: {unknown}")
    if get_user(c, tg_id) is None:
        fields.setdefault("created_at", now().isoformat())
        cols = ["tg_id", *fields]
        c.execute(
            f"INSERT INTO users ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            (tg_id, *fields.values()),
        )
    elif fields:
        sets = ",".join(f"{k}=?" for k in fields)
        c.execute(f"UPDATE users SET {sets} WHERE tg_id=?", (*fields.values(), tg_id))


USER_TABLES = ("txns", "incomes", "tabung", "simpanan", "closures", "events", "geng_members", "reviews", "users")
TRASH_DAYS = 7  # a deleted account can be brought back for this long, then it's gone for good


def delete_user_data(c: sqlite3.Connection, tg_id: int, keep_copy: bool = False) -> None:
    """keep_copy: a real "delete my data" from the user, so a slip of the finger can be undone
    for TRASH_DAYS days. Demo data is never kept."""
    user = get_user(c, tg_id)
    if keep_copy and user is not None and not user["is_demo"]:
        data = {t: [dict(r) for r in c.execute(f"SELECT * FROM {t} WHERE tg_id=?", (tg_id,))]
                for t in USER_TABLES}
        c.execute("INSERT OR REPLACE INTO trash (tg_id, deleted_at, data) VALUES (?,?,?)",
                  (tg_id, now().isoformat(), json.dumps(data)))
    for table in USER_TABLES:
        c.execute(f"DELETE FROM {table} WHERE tg_id=?", (tg_id,))


def trashed(c: sqlite3.Connection, tg_id: int) -> datetime | None:
    """When their data was deleted, if it can still be restored."""
    row = c.execute("SELECT deleted_at FROM trash WHERE tg_id=?", (tg_id,)).fetchone()
    if row is None:
        return None
    at = datetime.fromisoformat(row["deleted_at"])
    return at if now() - at < timedelta(days=TRASH_DAYS) else None


def restore_user_data(c: sqlite3.Connection, tg_id: int) -> bool:
    """Put back deleted data. Only for someone who hasn't started a new plan since."""
    user = get_user(c, tg_id)
    if trashed(c, tg_id) is None or (user is not None and not user["is_demo"]):
        return False
    if user is not None:  # trying the demo: the demo data makes way for the real data
        delete_user_data(c, tg_id)
    data = json.loads(c.execute("SELECT data FROM trash WHERE tg_id=?", (tg_id,)).fetchone()["data"])
    for table in USER_TABLES:
        cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
        for row in data.get(table, []):
            if table == "geng_members" and c.execute(
                    "SELECT 1 FROM gengs WHERE code=?", (row["code"],)).fetchone() is None:
                continue  # that geng is gone
            row = {k: v for k, v in row.items() if k in cols}
            c.execute(f"INSERT OR REPLACE INTO {table} ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                      tuple(row.values()))
    c.execute("DELETE FROM trash WHERE tg_id=?", (tg_id,))
    return True


def purge_trash(c: sqlite3.Connection) -> int:
    cutoff = (now() - timedelta(days=TRASH_DAYS)).isoformat()
    return c.execute("DELETE FROM trash WHERE deleted_at < ?", (cutoff,)).rowcount


# Transactions ----------------------------------------------------------------

def add_txn(c: sqlite3.Connection, tg_id: int, amount: float, category: str,
            merchant: str, source: str, file_uid: str | None = None,
            day: date | None = None) -> int:
    ts = now()
    cur = c.execute(
        "INSERT INTO txns (tg_id, ts, day, amount, category, merchant, source, file_uid)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (tg_id, ts.isoformat(), (day or ts.date()).isoformat(), amount, category,
         merchant, source, file_uid),
    )
    return int(cur.lastrowid)


def get_txn(c: sqlite3.Connection, tg_id: int, txn_id: int) -> sqlite3.Row | None:
    return c.execute(
        "SELECT * FROM txns WHERE id=? AND tg_id=? AND deleted=0", (txn_id, tg_id)
    ).fetchone()


def set_category(c: sqlite3.Connection, tg_id: int, txn_id: int, category: str) -> None:
    c.execute("UPDATE txns SET category=? WHERE id=? AND tg_id=?", (category, txn_id, tg_id))


def last_txn(c: sqlite3.Connection, tg_id: int) -> sqlite3.Row | None:
    return c.execute(
        "SELECT * FROM txns WHERE tg_id=? AND deleted=0 ORDER BY id DESC LIMIT 1", (tg_id,)
    ).fetchone()


def delete_last_txn(c: sqlite3.Connection, tg_id: int) -> sqlite3.Row | None:
    row = last_txn(c, tg_id)
    if row:
        c.execute("UPDATE txns SET deleted=1 WHERE id=?", (row["id"],))
    return row


def txns_on(c: sqlite3.Connection, tg_id: int, day: date) -> list[sqlite3.Row]:
    return c.execute(
        "SELECT * FROM txns WHERE tg_id=? AND day=? AND deleted=0 ORDER BY ts",
        (tg_id, day.isoformat()),
    ).fetchall()


def amounts_by_day(c: sqlite3.Connection, tg_id: int, category: str,
                   since: date) -> list[tuple[date, float]]:
    rows = c.execute(
        "SELECT day, amount FROM txns WHERE tg_id=? AND category=? AND deleted=0 AND day>=?",
        (tg_id, category, since.isoformat()),
    ).fetchall()
    return [(date.fromisoformat(r["day"]), r["amount"]) for r in rows]


# Income and tabung -------------------------------------------------------------

def add_income(c: sqlite3.Connection, tg_id: int, amount: float, kind: str,
               to_makan: float, to_tabung: float) -> None:
    ts = now()
    c.execute(
        "INSERT INTO incomes (tg_id, ts, day, amount, kind, to_makan, to_tabung)"
        " VALUES (?,?,?,?,?,?,?)",
        (tg_id, ts.isoformat(), ts.date().isoformat(), amount, kind, to_makan, to_tabung),
    )
    if to_tabung:
        add_tabung(c, tg_id, to_tabung, "income")


def add_tabung(c: sqlite3.Connection, tg_id: int, amount: float, reason: str,
               day: date | None = None) -> None:
    c.execute(
        "INSERT INTO tabung (tg_id, day, amount, reason) VALUES (?,?,?,?)",
        (tg_id, (day or today()).isoformat(), amount, reason),
    )


def tabung_total(c: sqlite3.Connection, tg_id: int) -> float:
    row = c.execute("SELECT COALESCE(SUM(amount),0) s FROM tabung WHERE tg_id=?", (tg_id,)).fetchone()
    return round(row["s"], 2)


def extra_makan_by_day(c: sqlite3.Connection, tg_id: int) -> dict[date, float]:
    """Money added to the makan pool: income share and tabung withdrawals."""
    out: dict[date, float] = {}
    for r in c.execute("SELECT day, to_makan FROM incomes WHERE tg_id=?", (tg_id,)):
        d = date.fromisoformat(r["day"])
        out[d] = out.get(d, 0.0) + r["to_makan"]
    for r in c.execute(
        "SELECT day, amount FROM tabung WHERE tg_id=? AND reason='withdraw'", (tg_id,)
    ):
        d = date.fromisoformat(r["day"])
        out[d] = out.get(d, 0.0) - r["amount"]  # withdrawals are stored negative
    return out


# Day closures -------------------------------------------------------------------

def saved_by_day(c: sqlite3.Connection, tg_id: int) -> dict[date, float]:
    return {
        date.fromisoformat(r["day"]): r["saved"]
        for r in c.execute("SELECT day, saved FROM closures WHERE tg_id=?", (tg_id,))
    }


def closures(c: sqlite3.Connection, tg_id: int) -> list[sqlite3.Row]:
    return c.execute("SELECT * FROM closures WHERE tg_id=? ORDER BY day", (tg_id,)).fetchall()


def add_closure(c: sqlite3.Connection, tg_id: int, day: date, budget: float,
                spent: float, saved: float) -> None:
    c.execute(
        "INSERT OR REPLACE INTO closures (tg_id, day, budget, spent, saved) VALUES (?,?,?,?,?)",
        (tg_id, day.isoformat(), budget, spent, saved),
    )


# Events (for the proof numbers) --------------------------------------------------

def log_event(c: sqlite3.Connection, tg_id: int, type_: str, **data) -> None:
    c.execute(
        "INSERT INTO events (tg_id, ts, type, data) VALUES (?,?,?,?)",
        (tg_id, now().isoformat(), type_, json.dumps(data)),
    )


# Web dashboard queries ----------------------------------------------------------------

def txns_since(c: sqlite3.Connection, tg_id: int, since: date, category: str | None = None,
               limit: int = 200) -> list[sqlite3.Row]:
    sql = "SELECT * FROM txns WHERE tg_id=? AND deleted=0 AND day>=?"
    args: list = [tg_id, since.isoformat()]
    if category:
        sql += " AND category=?"
        args.append(category)
    return c.execute(sql + " ORDER BY ts DESC LIMIT ?", (*args, limit)).fetchall()


def delete_txn(c: sqlite3.Connection, tg_id: int, txn_id: int) -> bool:
    cur = c.execute("UPDATE txns SET deleted=1 WHERE id=? AND tg_id=? AND deleted=0", (txn_id, tg_id))
    return cur.rowcount > 0


def top_places(c: sqlite3.Connection, tg_id: int, since: date, n: int = 5) -> list[sqlite3.Row]:
    return c.execute(
        "SELECT merchant, category, SUM(amount) total, COUNT(*) times FROM txns"
        " WHERE tg_id=? AND deleted=0 AND day>=? AND merchant<>''"
        " GROUP BY lower(merchant) ORDER BY total DESC LIMIT ?",
        (tg_id, since.isoformat(), n),
    ).fetchall()


GENG_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_GENGS = 10


def normalize_code(code: str) -> str:
    return "".join(ch for ch in str(code).upper() if ch.isalnum())[:6]


def geng_exists(c: sqlite3.Connection, code: str) -> bool:
    return c.execute("SELECT 1 FROM gengs WHERE code=?", (code,)).fetchone() is not None


def geng_create(c: sqlite3.Connection, tg_id: int, name: str) -> str:
    import secrets
    while True:
        code = "".join(secrets.choice(GENG_ALPHABET) for _ in range(6))
        if not geng_exists(c, code):
            break
    c.execute("INSERT INTO gengs (code, name, created_by, created_at) VALUES (?,?,?,?)",
              (code, name.strip()[:30] or "Geng Jimat", tg_id, now().isoformat()))
    geng_join(c, tg_id, code)
    return code


def geng_join(c: sqlite3.Connection, tg_id: int, code: str) -> None:
    c.execute("INSERT OR IGNORE INTO geng_members (code, tg_id, joined_at) VALUES (?,?,?)",
              (code, tg_id, now().isoformat()))


def geng_leave(c: sqlite3.Connection, tg_id: int, code: str) -> None:
    c.execute("DELETE FROM geng_members WHERE tg_id=? AND code=?", (tg_id, code))


def gengs_of(c: sqlite3.Connection, tg_id: int) -> list[sqlite3.Row]:
    return c.execute(
        "SELECT g.code, g.name FROM geng_members m JOIN gengs g ON g.code=m.code"
        " WHERE m.tg_id=? ORDER BY m.joined_at", (tg_id,)).fetchall()


def geng_members(c: sqlite3.Connection, code: str) -> list[sqlite3.Row]:
    return c.execute(
        "SELECT u.* FROM geng_members m JOIN users u ON u.tg_id=m.tg_id WHERE m.code=? ORDER BY m.joined_at",
        (code,),
    ).fetchall()



# Monthly reviews (payday check-in) ----------------------------------------------------------

def get_review(c: sqlite3.Connection, tg_id: int, review_id: int) -> sqlite3.Row | None:
    return c.execute("SELECT * FROM reviews WHERE id=? AND tg_id=?", (review_id, tg_id)).fetchone()


def review_for_cycle(c: sqlite3.Connection, tg_id: int, cycle_start: date) -> sqlite3.Row | None:
    return c.execute("SELECT * FROM reviews WHERE tg_id=? AND cycle_start=?",
                     (tg_id, cycle_start.isoformat())).fetchone()


def add_review(c: sqlite3.Connection, tg_id: int, cycle_start: date, cycle_end: date, tabung: float,
               goal_name: str, goal_target: float, achieved: bool | None) -> None:
    c.execute(
        "INSERT OR IGNORE INTO reviews (tg_id, cycle_start, cycle_end, tabung, goal_name, goal_target,"
        " achieved, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (tg_id, cycle_start.isoformat(), cycle_end.isoformat(), tabung, goal_name, goal_target,
         None if achieved is None else int(achieved), now().isoformat()),
    )


def update_review(c: sqlite3.Connection, review_id: int, **fields) -> None:
    allowed = {"reason", "note", "carry", "sent", "answered_at"}
    if set(fields) - allowed:
        raise ValueError(f"Unknown review fields: {set(fields) - allowed}")
    sets = ",".join(f"{k}=?" for k in fields)
    c.execute(f"UPDATE reviews SET {sets} WHERE id=?", (*fields.values(), review_id))


def reviews(c: sqlite3.Connection, tg_id: int, limit: int = 12) -> list[sqlite3.Row]:
    return c.execute("SELECT * FROM reviews WHERE tg_id=? ORDER BY cycle_start DESC LIMIT ?",
                     (tg_id, limit)).fetchall()


# Tabung Simpanan: the saving in their plan, counted once for every pay cycle ----------------

def simpanan_rows(c: sqlite3.Connection, tg_id: int) -> list[sqlite3.Row]:
    return c.execute("SELECT cycle_start, amount FROM simpanan WHERE tg_id=? ORDER BY cycle_start",
                     (tg_id,)).fetchall()


def simpanan_total(c: sqlite3.Connection, tg_id: int) -> float:
    row = c.execute("SELECT COALESCE(SUM(amount),0) s FROM simpanan WHERE tg_id=?", (tg_id,)).fetchone()
    return round(row["s"], 2)


def set_simpanan(c: sqlite3.Connection, tg_id: int, cycle_start: date, amount: float) -> None:
    c.execute("INSERT OR REPLACE INTO simpanan (tg_id, cycle_start, amount) VALUES (?,?,?)",
              (tg_id, cycle_start.isoformat(), round(amount, 2)))


def tabung_before(c: sqlite3.Connection, tg_id: int, day: date) -> float:
    row = c.execute("SELECT COALESCE(SUM(amount),0) s FROM tabung WHERE tg_id=? AND day<?",
                    (tg_id, day.isoformat())).fetchone()
    return round(row["s"], 2)


def touch(c: sqlite3.Connection, tg_id: int) -> None:
    """Remember the last day they used the bot or the website (at most one write a day)."""
    day = today().isoformat()
    c.execute("UPDATE users SET last_seen=? WHERE tg_id=? AND (last_seen IS NULL OR last_seen<>?)",
              (day, tg_id, day))
