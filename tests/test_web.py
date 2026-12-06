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
