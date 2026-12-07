"""A redeploy restarts the bot. Buttons on screen and half-answered plan questions must still work."""
from flow_harness import Harness, run

from bakibot import bot, config


async def _restart(h: Harness) -> Harness:
    await h.close()
    h2 = await Harness.create(bot.build_app, user_id=h.tg.user["id"], first_name=h.tg.user["first_name"])
    h2.tg.messages, h2.tg.log = h.tg.messages, h.tg.log  # same Telegram chat on screen
    h2.errors = h.errors
    return h2


def test_start_buttons_and_plan_survive_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "r.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=51, first_name="Amalia")
        try:
            await h.type("/start")
            h = await _restart(h)  # the screenshot: /start, then the bot was redeployed
            r = await h.tap("Set plan sebenar")
            assert "1/5" in r
            await h.type("600")
            h = await _restart(h)  # mid-plan: the answer so far is kept
            r = await h.type("25")
            assert "Duit masuk seterusnya" in r and "3/5" in r
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_start_demo_button_works_without_a_conversation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "d.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=52, first_name="Amalia")
        try:
            await h.type("/start")
            h = await _restart(h)
            r = await h.tap("Cuba demo dulu")
            assert "Mod demo siap" in r
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())
