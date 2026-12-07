from datetime import date

from bakibot import budget


def test_cycle_bounds_clamps_short_months():
    assert budget.cycle_bounds(date(2027, 2, 10), 31) == (date(2027, 1, 31), date(2027, 2, 28))
    assert budget.cycle_bounds(date(2026, 12, 25), 25) == (date(2026, 12, 25), date(2027, 1, 25))
    assert budget.cycle_bounds(date(2026, 12, 24), 25) == (date(2026, 11, 25), date(2026, 12, 25))


def test_suggest_plan():
    s = budget.suggest_plan(1200, 300, 100, 40, days=28)
    assert s.fuel_month == 160  # 4 weeks
    assert s.left_for_makan == 640
    assert round(s.daily_makan, 2) == 22.86
    s = budget.suggest_plan(300, 80, 50, 10, days=15)  # joined mid-month, 15 days to payday
    assert s.fuel_month == 21.43 and s.left_for_makan == 148.57
    assert round(s.daily_makan, 2) == 9.9


def test_snapshot_on_track():
    today = date(2026, 12, 1)  # cycle 25 Nov - 24 Dec, 24 days left
    s = budget.snapshot(today, 20, 25, 40, makan=[(today, 8)], fuel=[(today, 15)],
                        extra_makan=0, moved_to_tabung=0, tabung=0, first_day=today)
    assert s.days_left == 24
    assert s.today_budget == 20
    assert s.baki_today == 12
    assert s.fuel_baki == 25
    assert s.behind_plan == 0


def test_overspend_spreads_over_remaining_days():
    today = date(2026, 12, 1)
    s = budget.snapshot(today, 20, 25, 0, makan=[(today, 66)], fuel=[],
                        extra_makan=0, moved_to_tabung=0, tabung=0, first_day=today)
    assert s.over_today == 46
    assert round(s.tomorrow_budget, 2) == round(20 - 46 / 23, 2)


def test_close_days_moves_unspent_to_tabung():
    first = date(2026, 12, 1)
    makan = [(date(2026, 12, 1), 15), (date(2026, 12, 2), 25)]
    closures = budget.close_days(None, date(2026, 12, 3), first, 20, 25, makan, {}, {})
    assert [c.saved for c in closures] == [5, 0]
    assert budget.streak(closures) == 0
    assert closures[0].under and not closures[1].under


def test_joining_mid_cycle_gets_no_budget_for_earlier_days():
    today = date(2026, 12, 1)
    full = budget.snapshot(today, 20, 25, 0, [], [], 0, 0, 0)
    joined = budget.snapshot(today, 20, 25, 0, [], [], 0, 0, 0, first_day=today)
    assert full.today_budget == 25  # 30 days of budget squeezed into 24
    assert joined.today_budget == 20


def test_allocate_income():
    assert budget.allocate_income(100, "split") == (50, 50)
    assert budget.allocate_income(100, "gap", gap=40) == (70, 30)
    assert budget.allocate_income(100, "tabung") == (0, 100)
    assert budget.allocate_income(30, "gap", gap=40) == (30, 0)
