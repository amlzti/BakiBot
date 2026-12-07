"""Onboarding must refuse a plan that spends more than the money coming in."""
import asyncio
from types import SimpleNamespace

from bakibot import bot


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
    up, _ = text_update("25")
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

    up, msg = text_update("40")  # 160 a month > 141.70 left
    assert run(bot.got_fuel(up, ctx)) == bot.ASK_FUEL
    assert "❌" in msg.replies[-1]
    up, msg = text_update("20")
    assert run(bot.got_fuel(up, ctx)) == bot.ASK_AIM
    assert "RM61.70" in msg.replies[-1]


def test_total_over_income_is_refused():
    ctx = SimpleNamespace(user_data={"plan": {"income": 500.0, "items": {}, "waiting": None,
                                              "commitments": 0.0}})
    up, msg = text_update("600")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_COMMIT
    assert "❌" in msg.replies[-1]
    up, msg = text_update("300")
    assert run(bot.got_commit(up, ctx)) == bot.ASK_SAVE
    assert ctx.user_data["plan"]["commitments"] == 300


def test_menu_has_every_feature():
    datas = [b.callback_data for row in bot.menu_kb().inline_keyboard for b in row if b.callback_data]
    for key in ("baki", "hari", "undo", "tabung", "duitmasuk", "plan", "geng", "demo", "padam"):
        assert f"mn:{key}" in datas
        assert key == "plan" or key in bot.MENU_ACTIONS
