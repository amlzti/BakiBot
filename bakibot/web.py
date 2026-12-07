"""Web dashboard: a small JSON API plus one page, served from the same process as the bot.

Login, without passwords:
- Inside Telegram (Mini App), the page sends Telegram's signed `initData`, checked with the bot token.
- In a normal browser, the page uses a signed link the bot sends with /web.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import math
import re
import time as _time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

from . import budget, config, db, service
from .parsing import CATEGORIES, MAKAN

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
INIT_DATA_MAX_AGE = 7 * 24 * 3600
LINK_DAYS = 30


# Login -------------------------------------------------------------------------------------

def verify_init_data(init_data: str, bot_token: str, now: float | None = None) -> int | None:
    """Return the Telegram user id if Mini App initData is genuine and fresh."""
    try:
        pairs = dict(parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        return None
    received = pairs.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not received or not hmac.compare_digest(expected, received):
        return None
    if (_time.time() if now is None else now) - int(pairs.get("auth_date", "0")) > INIT_DATA_MAX_AGE:
        return None
    try:
        return int(json.loads(pairs["user"])["id"])
    except (KeyError, ValueError, TypeError):
        return None


def _link_key(bot_token: str) -> bytes:
    return hmac.new(b"BakiBotLink", bot_token.encode(), hashlib.sha256).digest()


def make_link_token(tg_id: int, bot_token: str, days: int = LINK_DAYS, now: float | None = None) -> str:
    payload = f"{tg_id}.{int((_time.time() if now is None else now) + days * 86400)}"
    sig = hmac.new(_link_key(bot_token), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(f"{payload}.{sig}".encode()).decode().rstrip("=")


def _parse_link_token(token: str, bot_token: str) -> tuple[int, int] | None:
    """(tg_id, expiry) when the signature is good, whether or not it has expired."""
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
        tg_id, exp, sig = raw.split(".")
        good = hmac.new(_link_key(bot_token), f"{tg_id}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(good, sig):
            return None
        return int(tg_id), int(exp)
    except (ValueError, UnicodeDecodeError, TypeError):
        return None


def read_link_token(token: str, bot_token: str, now: float | None = None,
                    last_seen: str | None = None) -> int | None:
    """A browser link stays good while they keep using BakiBot: it only lapses after
    LINK_DAYS days with no use of the bot or the website."""
    parsed = _parse_link_token(token, bot_token)
    if parsed is None:
        return None
    tg_id, exp = parsed
    now = _time.time() if now is None else now
    if exp >= now:
        return tg_id
    if last_seen:
        seen = datetime.strptime(last_seen, "%Y-%m-%d").replace(tzinfo=config.TZ).timestamp()
        if now - seen <= (LINK_DAYS + 1) * 86400:  # +1: last_seen is a day, not a moment
            return tg_id
    return None


def login_url(tg_id: int) -> str:
    return f"{config.WEB_URL.rstrip('/')}/?t={make_link_token(tg_id, config.BOT_TOKEN)}"


def _user_id(request: web.Request, c=None) -> int:
    init_data = request.headers.get("X-Init-Data", "")
    auth = request.headers.get("Authorization", "")
    tg_id = None
    if init_data:
        tg_id = verify_init_data(init_data, config.BOT_TOKEN)
    elif auth.startswith("Bearer "):
        parsed = _parse_link_token(auth[7:], config.BOT_TOKEN)
        user = db.get_user(c, parsed[0]) if parsed and c is not None else None
        tg_id = read_link_token(auth[7:], config.BOT_TOKEN, last_seen=user["last_seen"] if user else None)
    if tg_id is None:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "login"}), content_type="application/json")
    return tg_id


def _user(c, request: web.Request):
    user = db.get_user(c, _user_id(request, c))
    if user is None:
        raise web.HTTPForbidden(text=json.dumps({"error": "not_registered"}), content_type="application/json")
    db.touch(c, user["tg_id"])
    if user["paused"]:  # opening the dashboard counts as coming back: reminders on again
        db.save_user(c, user["tg_id"], paused=0)
        db.log_event(c, user["tg_id"], "resumed", source="web")
        user = db.get_user(c, user["tg_id"])
        if request.app.get("ptb") is not None:
            from .bot import schedule_user
            schedule_user(request.app["ptb"], user)
    return user


def ok(data) -> web.Response:
    return web.json_response(data)


async def _body(request: web.Request) -> dict:
    try:
        data = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise web.HTTPBadRequest(text='{"error":"json"}', content_type="application/json")
    return data if isinstance(data, dict) else {}


def _money(value, *, allow_zero: bool = False, maximum: float = 100000) -> float:
    try:
        amount = round(float(value), 2)
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(text='{"error":"amount"}', content_type="application/json")
    if not math.isfinite(amount) or amount < 0 or (amount == 0 and not allow_zero) or amount > maximum:
        raise web.HTTPBadRequest(text='{"error":"amount"}', content_type="application/json")
    return amount


def _id(value) -> int:
    """A database id from the request; anything else is a 400, never a crash."""
    text = str(value if value is not None else "").strip()
    if not text.isdigit() or len(text) > 15:
        raise web.HTTPBadRequest(text='{"error":"id"}', content_type="application/json")
    return int(text)


_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _label(value) -> str:
    """A reminder's own name: plain text, one line, short."""
    text = " ".join("".join(ch for ch in str(value or "") if ch.isprintable()).split())
    return text[:db.MAX_LABEL]


def _hhmm(value) -> str:
    text = str(value or "").strip()[:5]
    if not _TIME.fullmatch(text):
        raise web.HTTPBadRequest(text='{"error":"time"}', content_type="application/json")
    return text


# Shared shapes ----------------------------------------------------------------------------------

def _snap_json(s: budget.Snapshot) -> dict:
    return {
        "today_budget": round(s.today_budget, 2), "spent_today": round(s.spent_today, 2),
        "baki_today": round(s.baki_today, 2), "tomorrow_budget": round(s.tomorrow_budget, 2),
        "daily_aim": s.daily_aim, "fuel_limit": s.fuel_limit, "fuel_spent": round(s.fuel_spent_week, 2),
        "fuel_baki": round(s.fuel_baki, 2), "tabung": s.tabung, "next_payday": s.next_payday.isoformat(),
        "days_left": s.days_left, "pool_left": round(s.pool_left, 2),
    }


def _txn_json(r) -> dict:
    return {"id": r["id"], "day": r["day"], "ts": r["ts"], "amount": r["amount"],
            "category": r["category"], "merchant": r["merchant"], "source": r["source"]}


def _closed_by_day(c, tg_id: int) -> dict[str, dict]:
    return {r["day"]: {"budget": r["budget"], "spent": r["spent"], "saved": r["saved"]}
            for r in db.closures(c, tg_id)}


# API ---------------------------------------------------------------------------------------------

def _review_json(r) -> dict | None:
    if r is None:
        return None
    return {"id": r["id"], "cycle_start": r["cycle_start"], "cycle_end": r["cycle_end"], "tabung": r["tabung"],
            "goal_name": r["goal_name"], "goal_target": r["goal_target"],
            "achieved": None if r["achieved"] is None else bool(r["achieved"]),
            "reason": r["reason"], "reason_label": service.REASONS[r["reason"]][1] if r["reason"] else None,
            "note": r["note"], "carry": None if r["carry"] is None else bool(r["carry"]),
            "needs": service.review_needs(r)}


async def api_home(request: web.Request) -> web.Response:
    with db.connect() as c:
        user = _user(c, request)
        review = service.ensure_review(c, user)
        snap = service.snapshot(c, user)
        streak = service.current_streak(c, user["tg_id"])
        simpanan = db.simpanan_total(c, user["tg_id"])
        closed = list(_closed_by_day(c, user["tg_id"]).values())[-7:]
    avg = sum(x["spent"] for x in closed) / len(closed) if closed else 0.0
    runs_out = budget.run_out_day(snap.today, snap.pool_left, avg)
    lasts = runs_out is None or runs_out >= snap.next_payday
    return ok({
        "name": user["name"] or "kawan", "snapshot": _snap_json(snap), "streak": streak,
        "simpanan": simpanan,
        "goal": {"name": user["goal_name"], "target": user["goal_target"]},
        "review": _review_json(review) if review is not None and service.review_needs(review) else None,
        "reasons": {k: v[1] for k, v in service.REASONS.items()},
        "pace": {"avg_daily": round(avg, 2), "lasts_to_payday": lasts,
                 "runs_out": None if lasts else runs_out.isoformat(),
                 "keep_under": round(snap.today_budget, 2)},
    })


async def api_spending(request: web.Request) -> web.Response:
    period = request.query.get("range", "week")
    with db.connect() as c:
        user = _user(c, request)
        snap = service.snapshot(c, user)
        tg_id = user["tg_id"]
        if period == "month":
            start = max(snap.cycle_start, date.fromisoformat(user["first_day"]))
        else:
            start = snap.today - timedelta(days=6)
        spent: dict[str, float] = {}
        for d, a in db.amounts_by_day(c, tg_id, MAKAN, start):
            spent[d.isoformat()] = spent.get(d.isoformat(), 0.0) + a
        closed = _closed_by_day(c, tg_id)
        places = db.top_places(c, tg_id, start)
    days = []
    d = start
    while d <= snap.today:
        key = d.isoformat()
        limit = closed[key]["budget"] if key in closed else (snap.today_budget if d == snap.today else None)
        days.append({"day": key, "spent": round(spent.get(key, 0.0), 2), "budget": limit})
        d += timedelta(days=1)
    return ok({"range": period, "daily_aim": user["daily_aim"], "days": days,
               "places": [{"name": p["merchant"], "category": p["category"], "total": round(p["total"], 2),
                           "times": p["times"]} for p in places]})


async def api_history(request: web.Request) -> web.Response:
    cat = request.query.get("cat")
    cat = cat if cat in CATEGORIES else None
    with db.connect() as c:
        user = _user(c, request)
        rows = db.txns_since(c, user["tg_id"], db.today() - timedelta(days=90), cat)
    return ok({"today": db.today().isoformat(), "txns": [_txn_json(r) for r in rows]})


async def api_add_txn(request: web.Request) -> web.Response:
    data = await _body(request)
    amount = _money(data.get("amount"), maximum=10000)
    category = data.get("category") if data.get("category") in CATEGORIES else MAKAN
    merchant = str(data.get("merchant") or "").strip()[:60]
    with db.connect() as c:
        user = _user(c, request)
        txn_id = db.add_txn(c, user["tg_id"], amount, category, merchant, "web")
        db.log_event(c, user["tg_id"], "log", source="web", category=category, amount=amount)
    return ok({"id": txn_id})


async def api_edit_txn(request: web.Request) -> web.Response:
    txn_id = _id(request.match_info["id"])
    data = await _body(request) if request.method == "PATCH" else {}
    with db.connect() as c:
        user = _user(c, request)
        if db.get_txn(c, user["tg_id"], txn_id) is None:
            raise web.HTTPNotFound()
        if request.method == "DELETE":
            db.delete_txn(c, user["tg_id"], txn_id)
            db.log_event(c, user["tg_id"], "undo", txn=txn_id, source="web")
        elif data.get("category") in CATEGORIES:
            db.set_category(c, user["tg_id"], txn_id, data["category"])
            db.log_event(c, user["tg_id"], "category_change", txn=txn_id, to=data["category"], source="web")
    return ok({"ok": True})


async def api_tabung(request: web.Request) -> web.Response:
    with db.connect() as c:
        user = _user(c, request)
        snap = service.snapshot(c, user)
        recent = [{"day": r["day"], "saved": r["saved"]} for r in db.closures(c, user["tg_id"])][-7:][::-1]
        months = [_review_json(r) for r in db.reviews(c, user["tg_id"])]
        simpanan = [{"cycle_start": r["cycle_start"], "amount": r["amount"]}
                    for r in db.simpanan_rows(c, user["tg_id"])][::-1]
    return ok({"total": snap.tabung, "goal": {"name": user["goal_name"], "target": user["goal_target"]},
               "simpanan": {"total": round(sum(r["amount"] for r in simpanan), 2), "per_cycle": user["saving_aim"],
                            "cycles": simpanan[:6]},
               "recent": recent, "months": months,
               # for "how it works", in their own numbers
               "today": {"budget": snap.today_budget, "spent": snap.spent_today, "left": snap.baki_today},
               "plan_saving": user["saving_aim"]})


async def api_review(request: web.Request) -> web.Response:
    data = await _body(request)
    with db.connect() as c:
        user = _user(c, request)
        review = db.get_review(c, user["tg_id"], _id(data.get("id")))
        if review is None:
            raise web.HTTPNotFound()
        reason = data.get("reason")
        if reason is not None and reason not in service.REASONS:
            raise web.HTTPBadRequest(text='{"error":"reason"}', content_type="application/json")
        if reason == "lain" and not str(data.get("note") or "").strip():
            raise web.HTTPBadRequest(text='{"error":"note"}', content_type="application/json")
        carry = data.get("carry")
        review = service.answer_review(c, user["tg_id"], review, reason=reason, note=str(data.get("note") or ""),
                                       carry=None if carry is None else bool(carry))
    return ok(_review_json(review))


async def api_goal(request: web.Request) -> web.Response:
    data = await _body(request)
    name = str(data.get("name") or "").strip()[:40]
    target = _money(data.get("target"), allow_zero=True)
    with db.connect() as c:
        user = _user(c, request)
        db.save_user(c, user["tg_id"], goal_name=name, goal_target=target)
        db.log_event(c, user["tg_id"], "goal_set", name=name, target=target)
    return ok({"ok": True})


async def api_settings(request: web.Request) -> web.Response:
    with db.connect() as c:
        user = _user(c, request)
        if request.method == "POST":
            data = await _body(request)
            aim = _money(data.get("daily_aim"), maximum=500)
            fuel = _money(data.get("fuel_weekly"), allow_zero=True, maximum=2000)
            try:
                payday = date.fromisoformat(str(data.get("next_payday")))
            except ValueError:
                raise web.HTTPBadRequest(text='{"error":"payday"}', content_type="application/json")
            db.save_user(c, user["tg_id"], daily_aim=aim, fuel_weekly=fuel, payday_day=payday.day)
            if payday.day != user["payday_day"]:  # this cycle's simpanan moves with it, not counted twice
                service.set_plan_simpanan(c, user["tg_id"], user, payday.day, user["saving_aim"])
            db.log_event(c, user["tg_id"], "settings", daily_aim=aim, fuel_weekly=fuel, payday_day=payday.day)
            user = db.get_user(c, user["tg_id"])
        snap = service.snapshot(c, user)
    return ok({"daily_aim": user["daily_aim"], "fuel_weekly": user["fuel_weekly"],
               "next_payday": snap.next_payday.isoformat(), "floor": user["floor"],
               "reminders": db.meal_reminders(user), "labels": db.reminder_labels(user),
               "recap_time": user["recap_time"],
               "max_reminders": db.MAX_REMINDERS})


async def api_reminders(request: web.Request) -> web.Response:
    """Meal check-in times ("Dah makan?") and the nightly summary time."""
    data = await _body(request)
    items = data.get("reminders")
    if not isinstance(items, list) or len(items) > db.MAX_REMINDERS:
        raise web.HTTPBadRequest(text='{"error":"reminders"}', content_type="application/json")
    labels: dict[str, str] = {}
    for item in items:  # "13:30", or {"time": "13:30", "label": "Lepas gym"}
        at = _hhmm(item.get("time") if isinstance(item, dict) else item)
        label = _label(item.get("label") if isinstance(item, dict) else "")
        labels[at] = label
    times = sorted(labels)
    labels = {t: v for t, v in labels.items() if v}
    recap = _hhmm(data.get("recap_time"))
    with db.connect() as c:
        user = _user(c, request)
        db.save_user(c, user["tg_id"], reminders=json.dumps(times), reminder_labels=json.dumps(labels),
                     recap_time=recap)
        db.log_event(c, user["tg_id"], "reminders_set", reminders=times, recap_time=recap)
        user = db.get_user(c, user["tg_id"])
    ptb = request.app.get("ptb")
    if ptb is not None:  # move the Telegram reminders to the new times straight away
        from .bot import schedule_user
        schedule_user(ptb, user)
    return ok({"reminders": times, "labels": labels, "recap_time": recap})


async def api_delete_me(request: web.Request) -> web.Response:
    with db.connect() as c:
        user = _user(c, request)
        db.delete_user_data(c, user["tg_id"], keep_copy=True)
    ptb = request.app.get("ptb")
    if ptb is not None:
        from .bot import unschedule_user
        unschedule_user(ptb, user["tg_id"])
    return ok({"ok": True})


async def api_geng(request: web.Request) -> web.Response:
    with db.connect() as c:
        user = _user(c, request)
        tg_id = user["tg_id"]
        result, made, cheer = None, None, None
        if request.method == "POST":
            data = await _body(request)
            action = data.get("action")
            if action == "create":
                result, made = service.geng_create_named(c, tg_id, str(data.get("name") or ""))
            elif action == "join":
                result, _ = service.geng_join_code(c, tg_id, str(data.get("code") or ""))
            elif action == "leave":
                service.geng_leave_code(c, tg_id, str(data.get("code") or ""))
                result = "ok"
            elif action == "cheer":
                code = str(data.get("code") or "")
                result, friend = service.geng_cheer(c, tg_id, code, str(data.get("to") or ""))
                if result == "ok":
                    cheer = (code, friend)
        circles = service.geng_view(c, tg_id)
    if cheer and request.app.get("ptb") is not None:  # only a cheer messages a friend
        from .bot import notify_cheer
        code, friend = cheer
        name = next((g["name"] for g in circles if g["code"] == db.normalize_code(code)), "")
        await notify_cheer(request.app["ptb"].bot, user["name"], friend, name, request.app["ptb"])
    return ok({"result": result, "circles": circles, **({"code": made} if made else {})})


async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


async def api_link(request: web.Request) -> web.Response:
    """Inside the Telegram desktop app: hand the Mini App a browser login link, so it can open the full site."""
    tg_id = verify_init_data(request.headers.get("X-Init-Data", ""), config.BOT_TOKEN)
    if tg_id is None:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "login"}), content_type="application/json")
    base = (config.WEB_URL or f"https://{request.host}").rstrip("/")
    return ok({"url": f"{base}/?t={make_link_token(tg_id, config.BOT_TOKEN)}"})


async def demo(request: web.Request) -> web.Response:
    """Public demo for judges: the same page, with sample data mocked in the browser. No login."""
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    page = page.replace("<title>Bakibot</title>", "<title>Bakibot Demo</title>", 1)
    page = page.replace('<div id="layer"></div>', '<div id="layer"></div>\n<script src="/demo.js"></script>', 1)
    return web.Response(text=page, content_type="text/html", headers={"Cache-Control": "no-cache"})


async def demo_js(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "demo.js", headers={"Cache-Control": "no-cache"})


async def healthz(request: web.Request) -> web.Response:
    return web.Response(text="ok")


def build_web(ptb=None) -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app["ptb"] = ptb
    app.add_routes([
        web.get("/", index),
        web.get("/demo", demo),
        web.get("/demo.js", demo_js),
        web.get("/api/home", api_home),
        web.get("/api/link", api_link),
        web.get("/api/spending", api_spending),
        web.get("/api/history", api_history),
        web.post("/api/txns", api_add_txn),
        web.patch("/api/txns/{id:\\d+}", api_edit_txn),
        web.delete("/api/txns/{id:\\d+}", api_edit_txn),
        web.get("/api/tabung", api_tabung),
        web.post("/api/goal", api_goal),
        web.post("/api/review", api_review),
        web.get("/api/settings", api_settings),
        web.post("/api/settings", api_settings),
        web.post("/api/reminders", api_reminders),
        web.delete("/api/me", api_delete_me),
        web.get("/api/geng", api_geng),
        web.post("/api/geng", api_geng),
        web.get("/healthz", healthz),
    ])
    return app


async def start_web(ptb) -> web.AppRunner:
    runner = web.AppRunner(build_web(ptb), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()
    log.info("Web dashboard on port %s", config.PORT)
    return runner
