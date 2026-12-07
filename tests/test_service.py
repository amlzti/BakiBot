from datetime import date

import pytest

from bakibot import config, db, service


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    db.init()
    with db.connect() as c:
        db.save_user(c, 1, chat_id=1, name="A", income=1200, payday_day=25, commitments=300,
                     saving_aim=100, fuel_weekly=40, daily_aim=20, floor=10, lunch_time="13:30",
                     dinner_time="20:00", recap_time="22:00", first_day="2026-12-01", last_closed=None)
        yield c


def _txn(c, day, amount, cat="makan"):
    c.execute("INSERT INTO txns (tg_id, ts, day, amount, category, merchant, source)"
              " VALUES (1, ?, ?, ?, ?, '', 'text')", (day + "T12:00:00+08:00", day, amount, cat))


def test_lazy_closure_fills_tabung_once(conn):
    _txn(conn, "2026-12-01", 12)
    _txn(conn, "2026-12-02", 20)
    user = db.get_user(conn, 1)
    snap = service.snapshot(conn, user, today=date(2026, 12, 3))
    assert snap.tabung == 8
    assert snap.today_budget == 20  # saved money left the pool, so budget holds
    service.snapshot(conn, user, today=date(2026, 12, 3))
    assert db.tabung_total(conn, 1) == 8  # not counted twice
    assert service.current_streak(conn, 1) == 2


def test_withdraw_raises_budget(conn, monkeypatch):
    monkeypatch.setattr(db, "today", lambda: date(2026, 12, 2))
    _txn(conn, "2026-12-01", 5)
    user = db.get_user(conn, 1)
    before = service.snapshot(conn, user, today=date(2026, 12, 2))
    moved = service.withdraw_tabung(conn, 1, 100)
    assert moved == 15
    after = service.snapshot(conn, user, today=date(2026, 12, 2))
    assert after.tabung == 0
    assert after.today_budget > before.today_budget


def _review_user(conn, monkeypatch, goal=5000):
    db.save_user(conn, 1, goal_name="Earphones", goal_target=goal, payday_day=25, first_day="2026-11-20")
    monkeypatch.setattr(db, "today", lambda: date(2026, 12, 25))
    _txn(conn, "2026-11-20", 10)  # RM10 under budget that day
    return db.get_user(conn, 1)


def test_review_missed_goal_asks_reason_then_carry(conn, monkeypatch):
    user = _review_user(conn, monkeypatch)
    assert service.ensure_review(conn, user, today=date(2026, 12, 24))["cycle_start"] == "2026-11-20"
    r = service.ensure_review(conn, user, today=date(2026, 12, 25))
    assert (r["cycle_start"], r["cycle_end"]) == ("2026-11-25", "2026-12-24")
    assert r["achieved"] == 0 and service.review_needs(r) == "reason"
    assert service.ensure_review(conn, user, today=date(2026, 12, 25))["id"] == r["id"]  # made once
    r = service.answer_review(conn, 1, r, reason="makan")
    assert service.review_needs(r) == "carry"
    before = db.tabung_total(conn, 1)
    r = service.answer_review(conn, 1, r, carry=False)
    assert service.review_needs(r) is None and before > 0 and db.tabung_total(conn, 1) == 0


def test_review_carry_keeps_tabung_and_reached_goal_skips_reason(conn, monkeypatch):
    user = _review_user(conn, monkeypatch, goal=1)
    r = service.ensure_review(conn, user, today=date(2026, 12, 25))
    assert r["achieved"] == 1 and service.review_needs(r) == "carry"
    before = db.tabung_total(conn, 1)
    service.answer_review(conn, 1, r, carry=True)
    assert db.tabung_total(conn, 1) == before


def test_no_review_for_user_who_joined_this_cycle(conn):
    user = db.get_user(conn, 1)  # first_day 2026-12-01, payday 25
    assert service.ensure_review(conn, user, today=date(2026, 12, 20)) is None


def _user(c, tg_id, name):
    db.save_user(c, tg_id, chat_id=tg_id, name=name, income=1200, payday_day=25, commitments=300,
                 saving_aim=100, fuel_weekly=40, daily_aim=20, floor=10, lunch_time="13:30",
                 dinner_time="20:00", recap_time="22:00", first_day="2026-12-01", last_closed=None)


def test_geng_many_circles_join_and_leave(conn):
    _user(conn, 2, "B")
    status, kolej = service.geng_create_named(conn, 1, "Geng Kolej")
    _, rumah = service.geng_create_named(conn, 1, "Geng Rumah")
    assert status == "ok" and kolej != rumah
    assert service.geng_join_code(conn, 2, kolej.lower()) == ("ok", "Geng Kolej")
    assert service.geng_join_code(conn, 2, f" {rumah[:3]}-{rumah[3:]} ")[0] == "ok"
    assert service.geng_join_code(conn, 2, kolej)[0] == "already"
    assert service.geng_join_code(conn, 2, "ZZZZZZ")[0] == "notfound"
    view = service.geng_view(conn, 2)
    assert [g["name"] for g in view] == ["Geng Kolej", "Geng Rumah"]
    assert {m["name"] for m in view[0]["members"]} == {"A", "B"}
    assert "amount" not in str(view[0]["members"])
    service.geng_leave_code(conn, 2, kolej)
    assert [g["name"] for g in service.geng_view(conn, 2)] == ["Geng Rumah"]


def test_geng_limit(conn):
    for i in range(db.MAX_GENGS):
        assert service.geng_create_named(conn, 1, f"G{i}")[0] == "ok"
    assert service.geng_create_named(conn, 1, "one more") == ("full", None)
    _user(conn, 2, "B")
    _, code = service.geng_create_named(conn, 2, "B's")
    assert service.geng_join_code(conn, 1, code)[0] == "full"


def test_old_single_geng_table_is_migrated(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "old.db"
    monkeypatch.setattr(config, "DB_PATH", str(path))
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE geng (tg_id INTEGER PRIMARY KEY, code TEXT, joined_at TEXT)")
    raw.executemany("INSERT INTO geng VALUES (?,?,?)", [(1, "ABC234", "2026-12-01"), (2, "ABC234", "2026-12-02")])
    raw.commit(); raw.close()
    db.init()
    with db.connect() as c:
        assert db.geng_exists(c, "ABC234")
        assert c.execute("SELECT COUNT(*) FROM geng_members WHERE code='ABC234'").fetchone()[0] == 2
        assert c.execute("SELECT name FROM sqlite_master WHERE name='geng'").fetchone() is None


def test_demo_seed_fills_everything_and_is_hidden_from_real_users(conn):
    service.seed_demo(conn, 7, 7, "Judge")
    user = db.get_user(conn, 7)
    assert user["is_demo"] == 1
    snap = service.snapshot(conn, user)
    assert snap.tabung > 0 and service.current_streak(conn, 7) > 0
    review = service.ensure_review(conn, user)
    assert review is not None and service.review_needs(review) == "reason"
    circles = service.geng_view(conn, 7)
    assert circles[0]["code"] == service.DEMO_GENG[0] and len(circles[0]["members"]) == 4
    assert all(u["tg_id"] > 0 for u in db.all_users(conn))  # demo friends never get scheduled messages
    service.seed_demo(conn, 7, 7, "Judge")  # running /demo again starts fresh
    assert len(service.geng_view(conn, 7)[0]["members"]) == 4


def test_geng_motivation_and_privacy(conn):
    for i, name in ((2, "Hana"), (3, "Ravi")):
        db.save_user(conn, i, chat_id=i, name=name, income=1200, payday_day=25, commitments=300,
                     saving_aim=100, fuel_weekly=40, daily_aim=20, floor=10, lunch_time="13:30",
                     dinner_time="20:00", recap_time="22:00", first_day="2026-11-25", last_closed=None)
    status, code = service.geng_create_named(conn, 1, "Geng Kolej")
    service.geng_join_code(conn, 2, code)
    today = date(2026, 12, 9)  # Wednesday
    for day in ("2026-12-01", "2026-12-02", "2026-12-03"):  # last week: Hana under, Ravi over
        _txn_for(conn, 2, day, 5)
    view = service.geng_view(conn, 1, today)[0]
    assert view["saved_week"] is None  # two people: a total would give away a friend's amount
    assert view["last_week_winner"] == "Hana"
    service.geng_join_code(conn, 3, code)
    view = service.geng_view(conn, 1, today)[0]
    assert view["total"] == 3 and view["saved_week"] is not None
    assert all("tabung" not in m and "spent" not in m for m in view["members"])
    hana = next(m for m in view["members"] if m["name"] == "Hana")
    assert service.geng_cheer(conn, 1, code, hana["id"])[0] == "ok"
    assert service.geng_cheer(conn, 1, code, hana["id"])[0] == "already"
    me = next(m for m in view["members"] if m["you"])
    assert service.geng_cheer(conn, 1, code, me["id"])[0] == "self"


def _txn_for(c, tg_id, day, amount):
    c.execute("INSERT INTO txns (tg_id, ts, day, amount, category, merchant, source)"
              " VALUES (?, ?, ?, ?, 'makan', '', 'text')", (tg_id, day + "T12:00:00+08:00", day, amount))


def test_replan_mid_cycle_spreads_todays_money_from_today(conn):
    """Changing the plan mid-month: the new daily amount holds from today, and money from before
    the re-plan (extra income, savings) isn't counted again, it's already in 'what I have now'."""
    user = db.get_user(conn, 1)  # cycle 25 Nov - 24 Dec, first day 1 Dec, aim 20
    _txn(conn, "2026-12-01", 35)  # overspent before the re-plan
    db.add_income(conn, 1, 100, "elaun", 100, 0)
    service.snapshot(conn, user, today=date(2026, 12, 10))  # days before the re-plan get closed
    db.save_user(conn, 1, daily_aim=8, plan_start="2026-12-10")
    snap = service.snapshot(conn, db.get_user(conn, 1), today=date(2026, 12, 10))
    assert snap.today_budget == 8  # not dragged down by the old overspend, not raised by old income
    assert snap.days_left == 15 and round(snap.pool_left, 2) == 120
    _txn(conn, "2026-12-10", 5)
    nxt = service.snapshot(conn, db.get_user(conn, 1), today=date(2026, 12, 11))
    assert nxt.today_budget == 8  # under budget yesterday: the RM3 left went to the tabung


def test_deleted_data_can_be_restored_for_7_days(tmp_path, monkeypatch):
    from datetime import timedelta

    from bakibot import config, db
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    db.init()
    with db.connect() as c:
        db.save_user(c, 5, chat_id=5, name="A", income=900, payday_day=25, commitments=0, saving_aim=0,
                     fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day=db.today().isoformat(), last_closed=None)
        tid = db.add_txn(c, 5, 12, "makan", "nasi", "text")
        db.delete_user_data(c, 5, keep_copy=True)
        assert db.get_user(c, 5) is None and db.trashed(c, 5) is not None
        assert db.restore_user_data(c, 5)
        assert db.get_user(c, 5)["daily_aim"] == 20 and db.get_txn(c, 5, tid)["amount"] == 12
        assert db.trashed(c, 5) is None and not db.restore_user_data(c, 5)  # only once

        db.delete_user_data(c, 5, keep_copy=True)
        old = (db.now() - timedelta(days=8)).isoformat()
        c.execute("UPDATE trash SET deleted_at=?", (old,))
        assert db.trashed(c, 5) is None and not db.restore_user_data(c, 5)  # too late
        assert db.purge_trash(c) == 1  # and gone for good

        db.save_user(c, 6, chat_id=6, name="B", income=900, payday_day=25, commitments=0, saving_aim=0,
                     fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day=db.today().isoformat(), last_closed=None)
        db.delete_user_data(c, 6, keep_copy=True)
        db.save_user(c, 6, chat_id=6, name="B", income=500, payday_day=25, commitments=0, saving_aim=0,
                     fuel_weekly=0, daily_aim=9, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day=db.today().isoformat(), last_closed=None)
        assert not db.restore_user_data(c, 6)  # a new real plan is never overwritten
        assert db.get_user(c, 6)["daily_aim"] == 9


def test_duplicate_circles_from_the_create_bug_are_removed(tmp_path, monkeypatch):
    from datetime import timedelta

    from bakibot import config, db
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "dup.db"))
    db.init()
    t0 = db.now()

    def make(code, name, by, minutes, members):
        with db.connect() as c:
            c.execute("INSERT INTO gengs VALUES (?,?,?,?)", (code, name, by, (t0 + timedelta(minutes=minutes)).isoformat()))
            for m in members:
                c.execute("INSERT INTO geng_members VALUES (?,?,?)", (code, m, t0.isoformat()))

    for i in range(10):  # ten taps on Create
        make(f"DUP00{i}", "Geng CODEFORCE", 1, i * 0.1, [1])
    make("LATER1", "Geng CODEFORCE", 1, 60, [1])    # an hour later: on purpose, kept
    make("FRIEND", "Geng Kolej", 2, 0, [2])
    make("FRIEN2", "Geng Kolej", 2, 1, [2, 3])      # someone joined it: kept
    make("SOLO01", "Geng Kolej", 4, 0, [4])         # someone else's circle with the same name: kept
    for i in range(4):  # another user already tapped Leave on the first two copies
        make(f"LEFT0{i}", "Geng Rumah", 5, i * 0.1, [] if i < 2 else [5])
    db.init()  # runs at every start
    with db.connect() as c:
        mine = lambda who: sorted(r["code"] for r in c.execute("SELECT code FROM geng_members WHERE tg_id=?", (who,)))
        assert mine(1) == ["DUP000", "LATER1"]
        assert mine(5) == ["LEFT02"]  # still in exactly one, not zero
        assert sorted(r["code"] for r in c.execute("SELECT code FROM gengs WHERE created_by IN (2, 4)")) == \
            ["FRIEN2", "FRIEND", "SOLO01"]


def test_tabung_simpanan_counts_the_plan_saving_once_per_pay_cycle(tmp_path, monkeypatch):
    from datetime import date

    from bakibot import config, db, service
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "simp.db"))
    db.init()
    d = date(2026, 12, 7)
    with db.connect() as c:
        db.save_user(c, 5, chat_id=5, name="A", income=900, payday_day=25, commitments=0, saving_aim=50,
                     fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day=d.isoformat(), last_closed=None)
        service.set_plan_simpanan(c, 5, None, 25, 50, d)            # plan set
        user = db.get_user(c, 5)
        for day in (d, date(2026, 12, 20)):                          # same cycle: once only
            service.snapshot(c, user, day)
        assert db.simpanan_total(c, 5) == 50
        service.snapshot(c, user, date(2026, 12, 26))               # money came in on the 25th
        assert db.simpanan_total(c, 5) == 100
        assert [r["cycle_start"] for r in db.simpanan_rows(c, 5)] == ["2026-11-25", "2026-12-25"]

        old = db.get_user(c, 5)                                      # re-plan mid-cycle: replaced, not added
        db.save_user(c, 5, saving_aim=80)
        service.set_plan_simpanan(c, 5, old, 25, 80, date(2026, 12, 28))
        assert db.simpanan_total(c, 5) == 130

        old = db.get_user(c, 5)                                      # payday moved: still counted once
        db.save_user(c, 5, payday_day=1)
        service.set_plan_simpanan(c, 5, old, 1, 80, date(2026, 12, 28))
        service.snapshot(c, db.get_user(c, 5), date(2026, 12, 29))
        assert db.simpanan_total(c, 5) == 130

        db.save_user(c, 5, saving_aim=0)                             # no saving: nothing added
        service.snapshot(c, db.get_user(c, 5), date(2027, 1, 2))
        assert db.simpanan_total(c, 5) == 130
        assert service.snapshot(c, db.get_user(c, 5), date(2027, 1, 2)).tabung >= 0  # Tabung Goal untouched

        db.delete_user_data(c, 5, keep_copy=True)                    # deleted with the rest, and restored
        assert db.simpanan_total(c, 5) == 0
        assert db.restore_user_data(c, 5) and db.simpanan_total(c, 5) == 130
