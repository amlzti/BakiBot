"""Glue between the database and the budget maths."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, timedelta

from . import budget, db
from .parsing import MAKAN, MINYAK


def _first_day(user: sqlite3.Row) -> date:
    return date.fromisoformat(user["first_day"])


def _plan_from(user: sqlite3.Row) -> date:
    """Budget counts from here: the first day, or the day of a re-plan made mid-cycle.
    Earlier days of that cycle are already closed, and the money the user has now is
    what the new plan spreads over the days left."""
    start = _first_day(user)
    if "plan_start" in user.keys() and user["plan_start"]:
        start = max(start, date.fromisoformat(user["plan_start"]))
    return start


def close_finished_days(c: sqlite3.Connection, user: sqlite3.Row, today: date) -> list[budget.Closure]:
    """Close every finished day; unspent makan budget moves to the tabung."""
    last = date.fromisoformat(user["last_closed"]) if user["last_closed"] else None
    if last is not None and last >= today - date.resolution:
        return []
    tg_id = user["tg_id"]
    makan = db.amounts_by_day(c, tg_id, MAKAN, _first_day(user))
    new = budget.close_days(
        last_closed=last, today=today, first_day=_plan_from(user),
        daily_aim=user["daily_aim"], payday_day=user["payday_day"], makan=makan,
        extra_by_day=db.extra_makan_by_day(c, tg_id),
        saved_before=db.saved_by_day(c, tg_id),
    )
    for cl in new:
        db.add_closure(c, tg_id, cl.day, cl.budget, cl.spent, cl.saved)
        if cl.saved > 0:
            db.add_tabung(c, tg_id, cl.saved, "saved", day=cl.day)
    if new:
        db.save_user(c, tg_id, last_closed=new[-1].day.isoformat())
    return new


def ensure_simpanan(c: sqlite3.Connection, user: sqlite3.Row, today: date) -> None:
    """Every pay cycle, the saving in their plan goes into the Tabung Simpanan once."""
    if not user["saving_aim"] or user["saving_aim"] <= 0:
        return
    start, _ = budget.cycle_bounds(today, user["payday_day"])
    if c.execute("SELECT 1 FROM simpanan WHERE tg_id=? AND cycle_start=?",
                 (user["tg_id"], start.isoformat())).fetchone() is None:
        db.set_simpanan(c, user["tg_id"], start, user["saving_aim"])


def set_plan_simpanan(c: sqlite3.Connection, tg_id: int, old: sqlite3.Row | None, payday_day: int,
                      saving: float, today: date | None = None) -> None:
    """A new or changed plan: this cycle's simpanan is the new plan's saving (not added twice)."""
    today = today or db.today()
    if old is not None:  # the cycle they were in, by the old payday
        old_start, _ = budget.cycle_bounds(today, old["payday_day"])
        c.execute("DELETE FROM simpanan WHERE tg_id=? AND cycle_start>=?", (tg_id, old_start.isoformat()))
    start, _ = budget.cycle_bounds(today, payday_day)
    c.execute("DELETE FROM simpanan WHERE tg_id=? AND cycle_start>=?", (tg_id, start.isoformat()))
    if saving > 0:
        db.set_simpanan(c, tg_id, start, saving)


def snapshot(c: sqlite3.Connection, user: sqlite3.Row, today: date | None = None) -> budget.Snapshot:
    today = today or db.today()
    user = db.get_user(c, user["tg_id"])  # refresh after closures
    close_finished_days(c, user, today)
    ensure_simpanan(c, user, today)
    user = db.get_user(c, user["tg_id"])
    tg_id = user["tg_id"]
    start, _ = budget.cycle_bounds(today, user["payday_day"])
    start = max(start, _plan_from(user))  # money from before a re-plan is in what they have now
    extra = sum(a for d, a in db.extra_makan_by_day(c, tg_id).items() if start <= d <= today)
    moved = sum(a for d, a in db.saved_by_day(c, tg_id).items() if start <= d < today)
    since = min(start, budget.week_start(today))
    return budget.snapshot(
        today=today, daily_aim=user["daily_aim"], payday_day=user["payday_day"],
        fuel_weekly=user["fuel_weekly"],
        makan=db.amounts_by_day(c, tg_id, MAKAN, since),
        fuel=db.amounts_by_day(c, tg_id, MINYAK, since),
        extra_makan=extra, moved_to_tabung=moved, tabung=db.tabung_total(c, tg_id),
        first_day=_plan_from(user),
    )


def current_streak(c: sqlite3.Connection, tg_id: int) -> int:
    rows = db.closures(c, tg_id)
    return budget.streak([
        budget.Closure(date.fromisoformat(r["day"]), r["budget"], r["spent"], r["saved"])
        for r in rows
    ])


def withdraw_tabung(c: sqlite3.Connection, tg_id: int, amount: float) -> float:
    """Move tabung money back into the makan budget. Returns the amount moved."""
    amount = round(min(amount, db.tabung_total(c, tg_id)), 2)
    if amount > 0:
        db.add_tabung(c, tg_id, -amount, "withdraw")
    return amount


# Monthly review on payday ---------------------------------------------------------------------

# Reasons a goal was missed: (Telegram label in BM, website label in English).
REASONS = {
    "makan": ("🍛 Makan terlebih", "Overspent on food"),
    "event": ("🎉 Belanja tak dirancang", "Unplanned spending"),
    "belajar": ("📚 Keperluan belajar", "Study needs"),
    "kecemasan": ("🚑 Kecemasan", "Emergency"),
    "duit": ("💸 Duit masuk lambat / kurang", "Money came late or less"),
    "tinggi": ("🎯 Goal terlalu tinggi", "Goal was too high"),
    "lain": ("✍️ Lain-lain", "Other"),
}


def ensure_review(c: sqlite3.Connection, user: sqlite3.Row, today: date | None = None) -> sqlite3.Row | None:
    """Make (once) the review of the pay cycle that just ended. None if the user is new this cycle."""
    today = today or db.today()
    start, _ = budget.cycle_bounds(today, user["payday_day"])
    first = _first_day(user)
    if first >= start:
        return None
    prev_start, _ = budget.cycle_bounds(start - timedelta(days=1), user["payday_day"])
    prev_start = max(prev_start, first)
    existing = db.review_for_cycle(c, user["tg_id"], prev_start)
    if existing is not None:
        return existing
    close_finished_days(c, db.get_user(c, user["tg_id"]), today)
    tabung = db.tabung_before(c, user["tg_id"], start)
    target = user["goal_target"] or 0.0
    achieved = None if target <= 0 else tabung >= target
    db.add_review(c, user["tg_id"], prev_start, start - timedelta(days=1), tabung,
                  user["goal_name"], target, achieved)
    db.log_event(c, user["tg_id"], "review_created", tabung=tabung, target=target, achieved=achieved)
    return db.review_for_cycle(c, user["tg_id"], prev_start)


def review_needs(review: sqlite3.Row) -> str | None:
    """What the review still needs: 'reason', 'carry' or None when done."""
    if review["carry"] is not None:
        return None
    if review["achieved"] == 0 and review["reason"] is None:
        return "reason"
    return "carry"


def answer_review(c: sqlite3.Connection, tg_id: int, review: sqlite3.Row, *, reason: str | None = None,
                  note: str = "", carry: bool | None = None) -> sqlite3.Row:
    if reason is not None and review["reason"] is None:
        if reason not in REASONS:
            raise ValueError("unknown reason")
        db.update_review(c, review["id"], reason=reason, note=note.strip()[:300])
        db.log_event(c, tg_id, "review_reason", reason=reason, note=note.strip()[:300])
    if carry is not None and review["carry"] is None:
        db.update_review(c, review["id"], carry=int(carry), answered_at=db.now().isoformat())
        if not carry:
            total = db.tabung_total(c, tg_id)
            if total > 0:
                db.add_tabung(c, tg_id, -total, "reset")
        db.log_event(c, tg_id, "review_carry", carry=carry)
    return db.get_review(c, tg_id, review["id"])


# Geng Jimat (savings circles) ------------------------------------------------------------------

GROUP_TOTAL_MIN = 3  # below this, a group total would give away a friend's amount


def member_key(code: str, tg_id: int) -> str:
    """Stable id for a member in one circle, without exposing their Telegram id."""
    return hashlib.sha256(f"{code}:{tg_id}".encode()).hexdigest()[:10]


def _cheers_today(c: sqlite3.Connection, today: date) -> list[tuple[int, dict]]:
    rows = c.execute("SELECT tg_id, data FROM events WHERE type='cheer' AND ts >= ?",
                     (today.isoformat(),)).fetchall()
    return [(r["tg_id"], json.loads(r["data"])) for r in rows]


def geng_view(c: sqlite3.Connection, tg_id: int, today: date | None = None) -> list[dict]:
    """The user's circles, built to motivate: ranking, weekly winner, group progress, cheers.

    Friends see streaks, on-track days and cheers. Never a member's own amounts; the group
    tabung total is only shown when the circle is big enough to hide who saved what.
    """
    today = today or db.today()
    monday = today - timedelta(days=today.weekday())
    last_monday = monday - timedelta(days=7)
    cheers = _cheers_today(c, today)
    out = []
    for g in db.gengs_of(c, tg_id):
        code = g["code"]
        members, saved_week = [], 0.0
        for m in db.geng_members(c, code):
            snap = snapshot(c, m, today)
            closed = {r["day"]: r for r in db.closures(c, m["tg_id"])}
            under = lambda r: r["spent"] <= r["budget"] + 1e-9
            week_under = sum(1 for d, r in closed.items() if monday.isoformat() <= d < today.isoformat() and under(r))
            week_under += 1 if snap.baki_today >= 0 else 0
            last_week = sum(1 for d, r in closed.items()
                            if last_monday.isoformat() <= d < monday.isoformat() and under(r))
            saved_week += sum(r["saved"] for d, r in closed.items() if d >= monday.isoformat())
            if snap.baki_today >= 0:
                status = "on_track"
            elif snap.over_today <= 0.2 * max(snap.today_budget, 1):
                status = "slightly_over"
            else:
                status = "over"
            key = member_key(code, m["tg_id"])
            members.append({
                "id": key, "name": m["name"] or "Kawan", "you": m["tg_id"] == tg_id,
                "streak": current_streak(c, m["tg_id"]), "under_today": snap.baki_today >= 0,
                "status": status, "week_under": week_under, "week_days": today.weekday() + 1,
                "last_week": last_week,
                "cheered": any(f == tg_id and d.get("code") == code and d.get("to") == key for f, d in cheers),
                "cheers_today": sum(1 for _, d in cheers if d.get("code") == code and d.get("to") == key),
            })
        members.sort(key=lambda m: (-m["streak"], -m["week_under"], not m["you"], m["name"].lower()))
        for i, m in enumerate(members):
            m["rank"] = i + 1 if m["streak"] > 0 else None
        best = max(members, key=lambda m: (m["last_week"], m["streak"]), default=None)
        out.append({
            "code": code, "name": g["name"], "members": members,
            "on_track": sum(1 for m in members if m["under_today"]), "total": len(members),
            "saved_week": round(saved_week, 2) if len(members) >= GROUP_TOTAL_MIN else None,
            "last_week_winner": best["name"] if best and best["last_week"] > 0 and len(members) > 1 else None,
        })
    return out


def geng_cheer(c: sqlite3.Connection, tg_id: int, code: str, to: str,
               today: date | None = None) -> tuple[str, sqlite3.Row | None]:
    """Cheer a friend once a day. Returns (status, friend): ok, already, self or notfound."""
    today = today or db.today()
    code = db.normalize_code(code)
    members = {member_key(code, m["tg_id"]): m for m in db.geng_members(c, code)}
    if member_key(code, tg_id) not in members or to not in members:
        return "notfound", None
    friend = members[to]
    if friend["tg_id"] == tg_id:
        return "self", None
    if any(f == tg_id and d.get("code") == code and d.get("to") == to for f, d in _cheers_today(c, today)):
        return "already", friend
    db.log_event(c, tg_id, "cheer", code=code, to=to)
    return "ok", friend


def geng_create_named(c: sqlite3.Connection, tg_id: int, name: str) -> tuple[str, str | None]:
    """Create a circle and join it. Returns (status, code): ok or full."""
    if len(db.gengs_of(c, tg_id)) >= db.MAX_GENGS:
        return "full", None
    code = db.geng_create(c, tg_id, name)
    db.log_event(c, tg_id, "geng", action="create")
    return "ok", code


def geng_leave_code(c: sqlite3.Connection, tg_id: int, code: str) -> None:
    db.geng_leave(c, tg_id, db.normalize_code(code))
    db.log_event(c, tg_id, "geng", action="leave")


def geng_join_code(c: sqlite3.Connection, tg_id: int, code: str) -> tuple[str, str | None]:
    """Join by code. Returns (status, circle name): ok, already, notfound or full."""
    code = db.normalize_code(code)
    row = c.execute("SELECT name FROM gengs WHERE code=?", (code,)).fetchone()
    if row is None:
        return "notfound", None
    mine = {g["code"] for g in db.gengs_of(c, tg_id)}
    if code in mine:
        return "already", row["name"]
    if len(mine) >= db.MAX_GENGS:
        return "full", row["name"]
    db.geng_join(c, tg_id, code)
    db.log_event(c, tg_id, "geng", action="join")
    return "ok", row["name"]


# Demo mode (for judges) -------------------------------------------------------------------------

DEMO_GENG = ("GENG26", "Geng Demo")
DEMO_FRIENDS = ((-101, "Hana"), (-102, "Mei Ling"), (-103, "Ravi"))
_PLACES = ("Kafe Fakulti", "Restoran Ali Maju", "Nasi Lemak Kak Ros", "Mamak Bistro", "Kedai Mee Bandung")


def _demo_profile(c: sqlite3.Connection, tg_id: int, chat_id: int, name: str, today: date) -> None:
    import json
    from . import config
    db.delete_user_data(c, tg_id, keep_copy=True)  # their real data, if any, can come back
    db.save_user(
        c, tg_id, chat_id=chat_id, name=name, income=1200, payday_day=min((today - timedelta(days=14)).day, 28),
        commitments=450, commitment_items=json.dumps({"sewa": 300, "phone": 50, "transport": 100}),
        goal_name="Earphone baru", goal_target=900, is_demo=1, saving_aim=100, fuel_weekly=40, daily_aim=20,
        floor=config.DEFAULT_FLOOR, lunch_time=config.DEFAULT_LUNCH.strftime("%H:%M"),
        dinner_time=config.DEFAULT_DINNER.strftime("%H:%M"), recap_time=config.DEFAULT_RECAP.strftime("%H:%M"),
        first_day=(today - timedelta(days=50)).isoformat(), last_closed=None,
    )


def _demo_txns(c: sqlite3.Connection, tg_id: int, today: date, seed: int, over_today: bool = False) -> None:
    import random
    rnd = random.Random(seed)
    rows = []
    k = abs(seed) % 4
    over_days = {40 + k, 26 + k, 9 + k}

    def add(day: date, hour: str, amount: float, cat: str, place: str) -> None:
        rows.append((tg_id, f"{day.isoformat()}T{hour}:00+08:00", day.isoformat(), amount, cat, place, "demo"))

    for back in range(50, 0, -1):
        day = today - timedelta(days=back)
        add(day, "12:10", rnd.choice((6.5, 8.0, 9.5, 11.0)), MAKAN, rnd.choice(_PLACES))
        if rnd.random() < 0.8:
            add(day, "19:40", rnd.choice((5.0, 6.5, 8.0)), MAKAN, rnd.choice(_PLACES))
        if back in over_days:
            add(day, "21:00", 14.0, MAKAN, "Makan birthday kawan")  # an over-budget day now and then
        if back % 7 == 2:
            add(day, "17:30", 22.0, MINYAK, "Petronas")
    add(today, "08:30", 6.5, MAKAN, "Kafe Fakulti")
    if over_today:
        add(today, "13:00", 18.0, MAKAN, "Restoran Ali Maju")
    c.executemany("INSERT INTO txns (tg_id, ts, day, amount, category, merchant, source) VALUES (?,?,?,?,?,?,?)",
                  rows)


def _ensure_demo_geng(c: sqlite3.Connection, today: date) -> str:
    code, name = DEMO_GENG
    if not db.geng_exists(c, code):
        c.execute("INSERT INTO gengs (code, name, created_by, created_at) VALUES (?,?,?,?)",
                  (code, name, DEMO_FRIENDS[0][0], db.now().isoformat()))
    for i, (fid, fname) in enumerate(DEMO_FRIENDS):
        friend = db.get_user(c, fid)
        if friend is None or friend["created_at"][:10] != today.isoformat():  # refresh once a day
            _demo_profile(c, fid, 0, fname, today)
            _demo_txns(c, fid, today, seed=fid, over_today=fname == "Ravi")
            db.geng_join(c, fid, code)
    return code


def seed_demo(c: sqlite3.Connection, tg_id: int, chat_id: int, name: str, today: date | None = None) -> None:
    """Replace this user's data with ~7 weeks of sample spending, a payday check-in and a demo Geng."""
    today = today or db.today()
    _demo_profile(c, tg_id, chat_id, name, today)
    _demo_txns(c, tg_id, today, seed=tg_id)
    user = db.get_user(c, tg_id)
    snapshot(c, user, today)  # close past days so the tabung and streak fill up
    ensure_review(c, db.get_user(c, tg_id), today)
    db.geng_join(c, tg_id, _ensure_demo_geng(c, today))
    db.log_event(c, tg_id, "demo")
