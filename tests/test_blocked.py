"""A user who blocks the bot keeps their data; reminders stop, and come back the moment they return."""
import asyncio
from types import SimpleNamespace

from aiohttp.test_utils import TestClient, TestServer
from flow_harness import FakeTelegram, Harness, run

from bakibot import bot, config, db, service
from bakibot.web import build_web, make_link_token

TOKEN = "123:TEST"


def _register(tg_id, name):
    with db.connect() as c:
        db.save_user(c, tg_id, chat_id=tg_id, name=name, income=1200, payday_day=25, commitments=0,
                     saving_aim=0, fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30",
                     dinner_time="20:00", recap_time="22:00", first_day=db.today().isoformat(), last_closed=None)
        return db.get_user(c, tg_id)


def _paused(tg_id):
    with db.connect() as c:
        return db.get_user(c, tg_id)["paused"]


def _jobs(app, tg_id):
    return sorted(j.name for j in app.job_queue.jobs() if j.name.startswith(f"{tg_id}:") and not j.removed)


def _job_ctx(h, data):
    return SimpleNamespace(job=SimpleNamespace(data=data), bot=h.app.bot, application=h.app)


def test_block_and_come_back(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.setattr(config, "BOT_TOKEN", TOKEN)

    async def main():
        h = await Harness.create(bot.build_app, user_id=21, first_name="Aina")
        try:
            bot.schedule_user(h.app, _register(21, "Aina"))
            await asyncio.sleep(0)
            full = ["21:chk:13:30", "21:chk:20:00", "21:recap"]
            assert _jobs(h.app, 21) == full

            # 1. Telegram tells the bot about the block, and later the unblock
            await h.block()
            assert _paused(21) == 1 and _jobs(h.app, 21) == []
            await h.block(False)
            assert _paused(21) == 0 and _jobs(h.app, 21) == full

            # 2. The block notice never arrived: the first failed reminder pauses them instead
            h.tg.blocked = True
            await bot.checkin_job(_job_ctx(h, (21, "13:30")))
            assert _paused(21) == 1 and _jobs(h.app, 21) == []
            await bot.recap_job(_job_ctx(h, 21))  # still paused, no crash

            # ...and any message when they're back turns reminders on, and gets a normal answer
            h.tg.blocked = False
            r = await h.type("📊 Baki")
            assert "Baki makan hari ni" in r
            with db.connect() as c:  # using the bot keeps their dashboard link alive
                assert db.get_user(c, 21)["last_seen"] == db.today().isoformat()
            assert _paused(21) == 0 and _jobs(h.app, 21) == full

            # 3. A restart doesn't schedule a paused user
            h.tg.blocked = True
            await bot.recap_job(_job_ctx(h, 21))
            assert _paused(21) == 1
            await bot.post_init(h.app)
            assert _jobs(h.app, 21) == []

            # 4. Opening the dashboard counts as coming back
            async with TestClient(TestServer(build_web(h.app))) as cl:
                auth = {"Authorization": "Bearer " + make_link_token(21, TOKEN)}
                assert (await cl.get("/api/home", headers=auth)).status == 200
            assert _paused(21) == 0 and _jobs(h.app, 21) == full
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_cheer_to_a_friend_who_blocked(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "c.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=31, first_name="Aina")
        friend = Harness(h.app, FakeTelegram(user_id=32, first_name="Hana"))
        friend.errors = h.errors
        try:
            _register(31, "Aina")
            _register(32, "Hana")
            with db.connect() as c:
                _, code = service.geng_create_named(c, 31, "Geng Kolej")
                service.geng_join_code(c, 32, code)
            friend.tg.blocked = True
            await h.type("/geng")
            await h.tap("👏 Hana")
            assert h.tg.toasts[-1] == "👏 Cheer dihantar ke Hana!"  # the cheerer isn't bothered
            assert _paused(32) == 1  # and the bot stops messaging Hana
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_payday_review_waits_for_a_blocked_user(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "r.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=41, first_name="Aina")
        try:
            with db.connect() as c:
                service.seed_demo(c, 41, 41, "Aina")  # has an unanswered payday review
                db.save_user(c, 41, is_demo=0)
            h.tg.blocked = True
            await bot.review_job(SimpleNamespace(bot=h.app.bot, application=h.app))
            assert _paused(41) == 1
            with db.connect() as c:
                assert all(not r["sent"] for r in db.reviews(c, 41))  # not lost: sent when they're back
            h.tg.blocked = False
            await h.type("/baki")  # back
            await bot.review_job(SimpleNamespace(bot=h.app.bot, application=h.app))
            assert "Bulan lepas dah tamat" in h.tg.last_bot()
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_button_guard_edge_cases():
    """conftest.py checks every button the tests produce; these are the cases that once slipped through."""
    # data that ends in 0 but is not an amount
    for data in ("rv:5:c:0", "rv:12:c:1", "gg:cheer:ABC234:abcdef0000", "tx:undo:10"):
        assert bot.valid_button(data), data
    for data in ("tx:amt:makan:0", "chk:0.00", "tb:0", "aim:0"):
        assert not bot.valid_button(data), data


def test_dashboard_geng_actions_with_the_bot_attached(tmp_path, monkeypatch):
    """On the real server the website runs with the bot attached. Create and join once crashed there
    (the circle was made but the page got an error), so every tap made another circle."""
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "g.db"))
    monkeypatch.setattr(config, "BOT_TOKEN", TOKEN)

    async def main():
        h = await Harness.create(bot.build_app, user_id=61, first_name="Amalia")
        friend = Harness(h.app, FakeTelegram(user_id=62, first_name="Hana"))
        friend.errors = h.errors
        try:
            _register(61, "Amalia")
            _register(62, "Hana")
            async with TestClient(TestServer(build_web(h.app))) as cl:
                me = {"Authorization": "Bearer " + make_link_token(61, TOKEN)}
                hana = {"Authorization": "Bearer " + make_link_token(62, TOKEN)}
                r = await cl.post("/api/geng", headers=me, json={"action": "create", "name": "Geng CODEFORCE"})
                assert r.status == 200
                j = await r.json()
                assert j["result"] == "ok" and len(j["code"]) == 6 and len(j["circles"]) == 1
                r = await cl.post("/api/geng", headers=hana, json={"action": "join", "code": j["code"]})
                assert r.status == 200 and (await r.json())["result"] == "ok"
                circle = (await r.json())["circles"][0]
                me_id = next(m["id"] for m in circle["members"] if m["name"] == "Amalia")
                r = await cl.post("/api/geng", headers=hana, json={"action": "cheer", "code": j["code"], "to": me_id})
                assert (await r.json())["result"] == "ok"
                assert "Hana cheer you" in h.tg.last_bot()
                r = await cl.post("/api/geng", headers=hana, json={"action": "leave", "code": j["code"]})
                assert r.status == 200 and (await r.json())["circles"] == []
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())
