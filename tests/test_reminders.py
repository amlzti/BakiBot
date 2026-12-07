"""Reminder times chosen on the website: saved, validated, and scheduled in Telegram."""
import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bakibot import bot, config, db
from bakibot.web import build_web, make_link_token

TOKEN = "123:TEST"


@pytest.fixture()
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "r.db"))
    monkeypatch.setattr(config, "BOT_TOKEN", TOKEN)
    db.init()
    with db.connect() as c:
        db.save_user(c, 5, chat_id=5, name="A", income=1200, payday_day=25, commitments=0, saving_aim=0,
                     fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day="2026-12-01", last_closed=None)
    return {"Authorization": "Bearer " + make_link_token(5, TOKEN)}


def _jobs(app, tg_id=5):
    return sorted(j.name for j in app.job_queue.jobs() if j.name.startswith(f"{tg_id}:") and not j.removed)


def test_default_is_lunch_and_dinner(setup):
    with db.connect() as c:
        assert db.meal_reminders(db.get_user(c, 5)) == ["13:30", "20:00"]


def test_save_reminders_and_reschedule(setup):
    ptb = bot.build_app(TOKEN)

    async def run():
        with db.connect() as c:
            bot.schedule_user(ptb, db.get_user(c, 5))
        await asyncio.sleep(0)
        assert _jobs(ptb) == ["5:chk:13:30", "5:chk:20:00", "5:recap"]
        async with TestClient(TestServer(build_web(ptb))) as cl:
            got = await (await cl.get("/api/settings", headers=setup)).json()
            assert got["reminders"] == ["13:30", "20:00"] and got["recap_time"] == "22:00"
            r = await cl.post("/api/reminders", headers=setup,
                              json={"reminders": ["20:00", "08:00", "12:30", "16:30", "12:30"], "recap_time": "21:30"})
            assert r.status == 200
            assert (await r.json())["reminders"] == ["08:00", "12:30", "16:30", "20:00"]
            assert _jobs(ptb) == ["5:chk:08:00", "5:chk:12:30", "5:chk:16:30", "5:chk:20:00", "5:recap"]
            got = await (await cl.get("/api/settings", headers=setup)).json()
            assert got["reminders"] == ["08:00", "12:30", "16:30", "20:00"] and got["recap_time"] == "21:30"
            for bad in ({"reminders": ["25:00"], "recap_time": "22:00"},
                        {"reminders": "13:00", "recap_time": "22:00"},
                        {"reminders": ["13:00"], "recap_time": ""},
                        {"reminders": [f"0{i}:00" for i in range(9)], "recap_time": "22:00"}):
                assert (await cl.post("/api/reminders", headers=setup, json=bad)).status == 400
            r = await cl.post("/api/reminders", headers=setup, json={"reminders": [], "recap_time": "22:00"})
            assert (await r.json())["reminders"] == []
            assert _jobs(ptb) == ["5:recap"]  # meal reminders off, nightly summary stays
            assert (await cl.post("/api/reminders", json={"reminders": [], "recap_time": "22:00"})).status == 401
        await asyncio.sleep(0)

    asyncio.run(run())


def test_checkin_wording_follows_the_time():
    assert bot.meal_word("08:00") == "pagi"
    assert bot.meal_word("13:30") == "tengah hari"
    assert bot.meal_word("16:30") == "petang"
    assert bot.meal_word("20:00") == "malam"


def test_reminders_can_have_their_own_names(setup):
    import sys
    sys.path.insert(0, "tests")
    from flow_harness import Harness

    async def run():
        h = await Harness.create(bot.build_app, user_id=5, first_name="A")
        try:
            async with TestClient(TestServer(build_web(h.app))) as cl:
                r = await cl.post("/api/reminders", headers=setup, json={"recap_time": "22:00", "reminders": [
                    {"time": "13:30", "label": "  Makan   lepas kelas "},
                    {"time": "16:30", "label": "Lepas gym 💪 <b>x</b>\n" + "a" * 40},
                    {"time": "20:00", "label": ""},          # no name: the usual "Dah makan malam?"
                    "08:00"]})                              # old shape still accepted
                j = await r.json()
                assert j["reminders"] == ["08:00", "13:30", "16:30", "20:00"]
                assert j["labels"]["13:30"] == "Makan lepas kelas"
                assert j["labels"]["16:30"].startswith("Lepas gym 💪 <b>x</b>") and len(j["labels"]["16:30"]) == 24
                assert "20:00" not in j["labels"] and "08:00" not in j["labels"]
                got = await (await cl.get("/api/settings", headers=setup)).json()
                assert got["labels"] == j["labels"]
            await h.call(bot.send_checkin(h.app.bot, 5, "13:30", force=True))
            assert h.tg.last_bot().startswith("🍛 Makan lepas kelas: dah makan? Berapa?")
            await h.call(bot.send_checkin(h.app.bot, 5, "20:00", force=True))
            assert h.tg.last_bot().startswith("🍛 Dah makan malam? Berapa?")
            with db.connect() as c:
                user = db.get_user(c, 5)
            assert "&lt;b&gt;" in bot.reminder_line(user) + bot.short_reminder_line(user) or \
                db.now().strftime("%H:%M") >= "16:30"  # names are escaped in HTML messages
            async with TestClient(TestServer(build_web(h.app))) as cl:  # removing a time drops its name
                r = await cl.post("/api/reminders", headers=setup,
                                  json={"recap_time": "22:00", "reminders": [{"time": "20:00", "label": "Dinner"}]})
                assert (await r.json())["labels"] == {"20:00": "Dinner"}
        finally:
            await h.close()
        assert not h.errors, h.errors

    asyncio.run(run())
