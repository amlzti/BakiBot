"""Onboarding must refuse a plan that spends more than the money coming in."""
import asyncio
from types import SimpleNamespace

from datetime import timedelta

from bakibot import bot, db


class FakeMessage:
    def __init__(self, text=""):
        self.text = text
        self.replies: list[str] = []

    async def reply_text(self, text, **kwargs):
        self.replies.append(text)


class FakeQuery:
    def __init__(self, data, message):
        self.data = data
        self.message = message

    async def answer(self, *a, **k):
        pass

    async def edit_message_reply_markup(self, *a, **k):
        pass


def run(coro):
    return asyncio.run(coro)


def text_update(text):
    msg = FakeMessage(text)
    return SimpleNamespace(message=msg, effective_message=msg, callback_query=None), msg


def button_update(data):
    msg = FakeMessage()
    q = FakeQuery(data, msg)
    return SimpleNamespace(message=None, effective_message=msg, callback_query=q), msg


def test_commitment_over_income_is_refused_and_balance_shown():
    ctx = SimpleNamespace(user_data={"plan": {}})
    up, _ = text_update("400.70")
    assert run(bot.got_income(up, ctx)) == bot.ASK_PAYDAY
    up, _ = text_update(str((db.today() + timedelta(days=15)).day))  # payday 15 days away
    assert run(bot.got_payday(up, ctx)) == bot.ASK_COMMIT

    run(bot.got_commit_button(button_update("cm:transport")[0], ctx))
    up, msg = text_update("109")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_COMMIT
    assert "RM291.70" in msg.replies[-1]  # balance after each commitment

    run(bot.got_commit_button(button_update("cm:ansuran")[0], ctx))
    up, msg = text_update("10400")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_COMMIT
    assert "❌" in msg.replies[-1]
    assert "ansuran" not in ctx.user_data["plan"]["items"]
    assert ctx.user_data["plan"]["waiting"] == "ansuran"  # re-enter straight away

    up, msg = text_update("100")
    run(bot.got_commit(up, ctx))
    assert ctx.user_data["plan"]["items"] == {"transport": 109, "ansuran": 100}
    assert "RM191.70" in msg.replies[-1]

    up, msg = button_update("cm:done")
    assert run(bot.got_commit_button(up, ctx)) == bot.ASK_SAVE

    up, msg = text_update("20000")
    assert run(bot.got_save(up, ctx)) == bot.ASK_SAVE
    assert "❌" in msg.replies[-1]
    up, msg = text_update("50")
    assert run(bot.got_save(up, ctx)) == bot.ASK_FUEL
    assert "RM141.70" in msg.replies[-1]

    up, msg = text_update("70")  # RM70 a week for 15 days = RM150 > 141.70 left
    assert run(bot.got_fuel(up, ctx)) == bot.ASK_FUEL
    assert "❌" in msg.replies[-1]
    up, msg = text_update("20")  # RM20 a week for 15 days = RM42.86
    assert run(bot.got_fuel(up, ctx)) == bot.ASK_AIM
    assert "RM98.84" in msg.replies[-1]  # left for food
    assert ctx.user_data["plan"]["suggested"] == 6.58  # 98.84 / 15 days, rounded down


def test_total_over_income_is_refused():
    ctx = SimpleNamespace(user_data={"plan": {"income": 500.0, "items": {}, "waiting": None,
                                              "commitments": 0.0, "days": 15}})
    up, msg = text_update("600")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_COMMIT
    assert "❌" in msg.replies[-1]
    up, msg = text_update("300")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_SAVE
    assert ctx.user_data["plan"]["commitments"] == 300


def test_menu_has_every_feature():
    datas = [b.callback_data for row in bot.menu_kb().inline_keyboard for b in row if b.callback_data]
    for key in ("baki", "hari", "undo", "tabung", "duitmasuk", "plan", "geng", "demo", "akaun"):
        assert f"mn:{key}" in datas
        assert key == "plan" or key in bot.MENU_ACTIONS


def _plan_at_fuel(income, commit, save, days):
    ctx = SimpleNamespace(user_data={"plan": {"income": income, "items": {}, "waiting": None,
                                              "commitments": commit, "saving_aim": save, "days": days}})
    return ctx


def test_food_comes_first_when_daily_food_is_unrealistic():
    """The screenshot: RM300, RM80 commitments, RM50 saving, RM40/week fuel left RM0.33 a day.

    Over 30 real days RM40/week no longer fits, so RM35/week (RM150) leaves RM0.66 a day."""
    ctx = _plan_at_fuel(300, 80, 50, 30)
    up, msg = text_update("35")
    assert run(bot.got_fuel(up, ctx)) == bot.ASK_AIM
    r = msg.replies[-1]
    assert "RM0.66/hari tak cukup untuk makan" in r
    assert "Simpanan RM50.00 → <b>RM0.00</b>" in r and "Minyak RM35.00 → <b>RM17.50</b>" in r
    assert "Makan jadi <b>RM4.83/hari</b>" in r and "komitmen" in r  # still tight: told why
    up, msg = button_update("fix:food")
    assert run(bot.got_fix(up, ctx)) == bot.ASK_AIM
    p = ctx.user_data["plan"]
    assert (p["saving_aim"], p["fuel_weekly"], p["suggested"]) == (0, 17.5, 4.83)


def test_food_first_takes_only_what_is_needed():
    ctx = _plan_at_fuel(600, 80, 200, 30)  # fuel RM20/week = RM85.71, food 234.29 = RM7.80/day
    up, msg = text_update("20")
    run(bot.got_fuel(up, ctx))
    assert "Simpanan RM200.00 → <b>RM134.29</b>" in msg.replies[-1]  # minyak untouched
    assert "Minyak RM20" not in msg.replies[-1]
    up, msg = button_update("fix:food")
    run(bot.got_fix(up, ctx))
    assert ctx.user_data["plan"]["suggested"] == 10.0
    assert "tak cukup" not in msg.replies[-1]
    up, msg = button_update("fix:food")  # tapping the old button again changes nothing
    run(bot.got_fix(up, ctx))
    assert ctx.user_data["plan"]["saving_aim"] == 134.29


def test_food_first_redo_goes_back_to_saving():
    ctx = _plan_at_fuel(300, 80, 50, 30)
    run(bot.got_fuel(text_update("35")[0], ctx))
    up, msg = button_update("fix:redo")
    assert run(bot.got_fix(up, ctx)) == bot.ASK_SAVE
    assert "4/5" in msg.replies[-1] and "elok simpanan 0 dulu" in msg.replies[-1]
