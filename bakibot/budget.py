"""Budget maths for BakiBot. Pure functions, no Telegram or database code.

Key idea: the daily makan budget is never fixed. Every day it is
    (makan money left in this pay cycle) / (days left until payday)
so overspending or extra income automatically spreads over the remaining days.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

FUEL_WEEKS_PER_MONTH = 4


def payday_in(year: int, month: int, payday_day: int) -> date:
    """Payday for a given month, clamped to the last day (e.g. 31 -> 28 Feb)."""
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(payday_day, last))


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def cycle_bounds(today: date, payday_day: int) -> tuple[date, date]:
    """Return (start, next_payday) of the pay cycle containing `today`.

    The cycle starts on the most recent payday (inclusive) and ends the day
    before the next payday.
    """
    this_month = payday_in(today.year, today.month, payday_day)
    if today >= this_month:
        ny, nm = _shift_month(today.year, today.month, 1)
        return this_month, payday_in(ny, nm, payday_day)
    py, pm = _shift_month(today.year, today.month, -1)
    return payday_in(py, pm, payday_day), this_month


@dataclass(frozen=True)
class PlanSuggestion:
    income: float           # money the user has now, to last until the next payday
    commitments: float
    saving_aim: float
    fuel_month: float       # fuel for the whole period (name kept for older callers)
    left_for_makan: float
    daily_makan: float
    days: int = 30


def fuel_for_days(fuel_weekly: float, days: int) -> float:
    return round(fuel_weekly * days / 7, 2)


def suggest_plan(income: float, commitments: float, saving_aim: float,
                 fuel_weekly: float, days: int = 30) -> PlanSuggestion:
    """Plan until the next payday: what is left for food after commitments, saving and fuel,
    spread over the days that are actually left (not a fixed 30)."""
    days = max(1, days)
    fuel = fuel_for_days(fuel_weekly, days)
    left = round(income - commitments - saving_aim - fuel, 2)
    daily = max(0.0, left / days)
    return PlanSuggestion(income, commitments, saving_aim, fuel, left, daily, days)


@dataclass(frozen=True)
class Snapshot:
    """Everything the bot needs to tell a user where they stand today."""
    today: date
    cycle_start: date
    next_payday: date
    days_left: int            # including today
    daily_aim: float
    today_budget: float       # makan budget for today, already adjusted
    spent_today: float
    baki_today: float         # can be negative when over budget
    tomorrow_budget: float    # if today's spending holds
    pool_left: float          # makan money left before today's spending
    fuel_limit: float
    fuel_spent_week: float
    fuel_baki: float
    tabung: float

    @property
    def over_today(self) -> float:
        return max(0.0, -self.baki_today)

    @property
    def behind_plan(self) -> float:
        """How far the cycle is behind the user's own aim (0 if on track)."""
        return max(0.0, (self.daily_aim - self.today_budget) * self.days_left)


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _sum(items: Iterable[tuple[date, float]], start: date, end: date) -> float:
    """Sum amounts with start <= day < end."""
    return sum(a for d, a in items if start <= d < end)


def makan_pool(daily_aim: float, cycle_start: date, next_payday: date,
               extra_makan: float, moved_to_tabung: float) -> float:
    """Total makan money for the cycle."""
    cycle_days = (next_payday - cycle_start).days
    return daily_aim * cycle_days + extra_makan - moved_to_tabung


def _plan_start(day: date, payday_day: int, first_day: date | None) -> tuple[date, date]:
    """Cycle bounds, but a user who joined mid-cycle only gets budget from their first day."""
    start, nxt = cycle_bounds(day, payday_day)
    if first_day is not None and first_day > start:
        start = first_day
    return start, nxt


def budget_for_day(day: date, daily_aim: float, payday_day: int,
                   makan: list[tuple[date, float]], extra_makan: float,
                   moved_to_tabung: float, first_day: date | None = None) -> float:
    """Makan budget for `day`, using spending before that day only."""
    start, nxt = _plan_start(day, payday_day, first_day)
    pool = makan_pool(daily_aim, start, nxt, extra_makan, moved_to_tabung)
    spent_before = _sum(makan, start, day)
    days_left = max(1, (nxt - day).days)
    return max(0.0, (pool - spent_before) / days_left)


def snapshot(today: date, daily_aim: float, payday_day: int, fuel_weekly: float,
             makan: list[tuple[date, float]], fuel: list[tuple[date, float]],
             extra_makan: float, moved_to_tabung: float, tabung: float,
             first_day: date | None = None) -> Snapshot:
    """Compute today's position.

    makan / fuel: (day, amount) for transactions.
    extra_makan: income or tabung withdrawals added to the makan pool this cycle.
    moved_to_tabung: unspent budget already moved to the tabung this cycle.
    first_day: the user's first day; earlier days in the cycle get no budget.
    """
    start, nxt = _plan_start(today, payday_day, first_day)
    pool = makan_pool(daily_aim, start, nxt, extra_makan, moved_to_tabung)
    spent_before = _sum(makan, start, today)
    spent_today = _sum(makan, today, today + timedelta(days=1))
    days_left = max(1, (nxt - today).days)
    pool_left = pool - spent_before
    today_budget = max(0.0, pool_left / days_left)
    baki = today_budget - spent_today
    if days_left > 1:
        # Unspent money goes to the tabung, so only overspending carries over.
        carried = min(0.0, baki)
        tomorrow = max(0.0, (pool_left - today_budget + carried) / (days_left - 1))
    else:
        tomorrow = 0.0
    ws = week_start(today)
    fuel_spent = _sum(fuel, ws, ws + timedelta(days=7))
    return Snapshot(
        today=today, cycle_start=start, next_payday=nxt, days_left=days_left,
        daily_aim=daily_aim, today_budget=today_budget, spent_today=spent_today,
        baki_today=baki, tomorrow_budget=tomorrow, pool_left=pool_left,
        fuel_limit=fuel_weekly, fuel_spent_week=fuel_spent,
        fuel_baki=fuel_weekly - fuel_spent, tabung=tabung,
    )


@dataclass(frozen=True)
class Closure:
    day: date
    budget: float
    spent: float
    saved: float

    @property
    def under(self) -> bool:
        return self.spent <= self.budget + 1e-9


def close_days(last_closed: date | None, today: date, first_day: date,
               daily_aim: float, payday_day: int,
               makan: list[tuple[date, float]],
               extra_by_day: dict[date, float],
               saved_before: dict[date, float]) -> list[Closure]:
    """Close every finished day from (last_closed + 1) up to yesterday.

    Unspent budget of a closed day moves to the tabung. Days are processed in
    order so each day's budget already accounts for earlier savings.

    extra_by_day: extra makan money per day (income or tabung withdrawals).
    saved_before: savings already recorded per day (closures done earlier).
    """
    day = (last_closed + timedelta(days=1)) if last_closed else first_day
    saved = dict(saved_before)
    out: list[Closure] = []
    while day < today:
        start, _ = _plan_start(day, payday_day, first_day)
        extra = sum(a for d, a in extra_by_day.items() if start <= d <= day)
        moved = sum(a for d, a in saved.items() if start <= d < day)
        budget = budget_for_day(day, daily_aim, payday_day, makan, extra, moved, first_day)
        spent = _sum(makan, day, day + timedelta(days=1))
        amount = round(max(0.0, budget - spent), 2)
        saved[day] = amount
        out.append(Closure(day, round(budget, 2), round(spent, 2), amount))
        day += timedelta(days=1)
    return out


def streak(closures: list[Closure]) -> int:
    """Consecutive most-recent days under budget."""
    count = 0
    for c in sorted(closures, key=lambda c: c.day, reverse=True):
        if not c.under:
            break
        count += 1
    return count


def allocate_income(amount: float, mode: str, gap: float = 0.0) -> tuple[float, float]:
    """Split extra money into (to_makan, to_tabung).

    mode: 'split' (half/half), 'tabung', 'makan', or 'gap' (cover the gap
    first, then split what is left).
    """
    if amount <= 0:
        return 0.0, 0.0
    if mode == "tabung":
        return 0.0, round(amount, 2)
    if mode == "makan":
        return round(amount, 2), 0.0
    if mode == "gap":
        cover = min(amount, max(0.0, gap))
        rest = amount - cover
        half = round(rest / 2, 2)
        return round(cover + (rest - half), 2), half
    half = round(amount / 2, 2)
    return round(amount - half, 2), half


def run_out_day(today: date, pool_left: float, avg_daily_spend: float) -> date | None:
    """Day the makan money runs out at the current pace (None if it lasts)."""
    if avg_daily_spend <= 0:
        return None
    days = int(pool_left // avg_daily_spend)
    return today + timedelta(days=max(0, days))
