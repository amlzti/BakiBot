import hashlib
import hmac
import json
from urllib.parse import urlencode

from bakibot.web import make_link_token, read_link_token, verify_init_data

TOKEN = "123:TEST"


def _init_data(user_id=42, auth_date=1_000_000, token=TOKEN):
    pairs = {"auth_date": str(auth_date), "query_id": "AAA", "user": json.dumps({"id": user_id, "first_name": "Aina"})}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


def test_init_data_accepts_genuine_and_rejects_forged():
    assert verify_init_data(_init_data(), TOKEN, now=1_000_100) == 42
    assert verify_init_data(_init_data(token="999:OTHER"), TOKEN, now=1_000_100) is None
    tampered = _init_data().replace("42", "43")
    assert verify_init_data(tampered, TOKEN, now=1_000_100) is None


def test_init_data_expires():
    assert verify_init_data(_init_data(), TOKEN, now=1_000_000 + 8 * 86400) is None


def test_link_token_round_trip_and_expiry():
    t = make_link_token(7, TOKEN, days=30, now=0)
    assert read_link_token(t, TOKEN, now=10) == 7
    assert read_link_token(t, TOKEN, now=31 * 86400) is None
    assert read_link_token(t, "999:OTHER", now=10) is None
    assert read_link_token("garbage", TOKEN) is None


def test_demo_page_needs_no_login():
    import asyncio
    from aiohttp.test_utils import TestClient, TestServer
    from bakibot.web import build_web

    async def run():
        async with TestClient(TestServer(build_web())) as cl:
            page = await (await cl.get("/demo")).text()
            assert '<script src="/demo.js"></script>' in page and "Bakibot Demo" in page
            js = await cl.get("/demo.js")
            assert js.status == 200 and "window.fetch" in await js.text()
            assert (await cl.get("/api/home")).status in (401, 403)  # the real API still needs login
    asyncio.run(run())


def test_browser_link_stays_alive_while_they_use_bakibot(tmp_path, monkeypatch):
    """The link lapses only after 30 days with no use of the bot or the website."""
    import asyncio
    import time
    from datetime import timedelta

    from aiohttp.test_utils import TestClient, TestServer

    from bakibot import config, db
    from bakibot.web import build_web

    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "l.db"))
    monkeypatch.setattr(config, "BOT_TOKEN", TOKEN)
    db.init()
    with db.connect() as c:
        db.save_user(c, 9, chat_id=9, name="A", income=900, payday_day=25, commitments=0, saving_aim=0,
                     fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30", dinner_time="20:00",
                     recap_time="22:00", first_day=db.today().isoformat(), last_closed=None)
    old = make_link_token(9, TOKEN, now=time.time() - 60 * 86400)  # made 60 days ago, "expired" 30 days ago

    def seen(days_ago):
        with db.connect() as c:
            db.save_user(c, 9, last_seen=(db.today() - timedelta(days=days_ago)).isoformat())

    async def status():
        async with TestClient(TestServer(build_web())) as cl:
            return (await cl.get("/api/home", headers={"Authorization": "Bearer " + old})).status

    seen(2)  # used the bot 2 days ago: the old link still works
    assert asyncio.run(status()) == 200
    with db.connect() as c:  # and opening it counts as use
        assert db.get_user(c, 9)["last_seen"] == db.today().isoformat()
    seen(45)  # nothing for 45 days: the link has lapsed
    assert asyncio.run(status()) == 401
    forged = old[:-2] + ("AA" if old[-2:] != "AA" else "BB")
    assert read_link_token(forged, TOKEN, last_seen=db.today().isoformat()) is None
