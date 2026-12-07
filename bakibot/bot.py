"""BakiBot Telegram handlers."""
from __future__ import annotations

import html
import json
import math
import logging
import os
import re
import warnings
from collections import Counter
from datetime import date, datetime, time, timedelta

from telegram import InlineKeyboardButton as Btn
from telegram import InlineKeyboardMarkup as Kb
from telegram import ForceReply, KeyboardButton, MenuButtonWebApp, ReplyKeyboardMarkup, Update, WebAppInfo
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import Forbidden
from telegram.ext import (
    Application, ApplicationHandlerStop, CallbackQueryHandler, ChatMemberHandler, CommandHandler, ContextTypes,
    TypeHandler, PersistenceInput, PicklePersistence,
    ConversationHandler, MessageHandler, filters,
)

from . import budget, config, db, service
from .parsing import CATEGORIES, CATEGORY_LABEL, LAIN, MAKAN, MINYAK, parse_amount, parse_log

log = logging.getLogger(__name__)
# Onboarding mixes text and button steps; per-chat tracking is what we want.
warnings.filterwarnings("ignore", message=".*per_message=False.*")

ASK_INCOME, ASK_PAYDAY, ASK_COMMIT, ASK_SAVE, ASK_FUEL, ASK_AIM, ASK_MODE = range(7)
HTML = ParseMode.HTML


def rm(x: float) -> str:
    return f"RM{x:,.2f}"


def esc(text: str) -> str:
    return html.escape(text or "")


def fmt_day(d) -> str:
    return d.strftime("%-d %b")


# Onboarding -------------------------------------------------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    with db.connect() as c:
        existing = db.get_user(c, user.id)
    msg = update.effective_message
    if update.callback_query:
        await update.callback_query.answer()
    elif existing and msg.text.startswith("/start"):
        await send_help(msg)
        return ConversationHandler.END
    context.user_data.clear()
    context.user_data["plan"] = {}
    if existing:
        await msg.reply_text(
            "📝 <b>Ubah plan bulanan</b>: 5 soalan. Plan lama kekal sampai you habis jawab "
            "(/batal untuk berhenti).\n\n"
            "<b>1/5</b> Berapa duit you <b>ada sekarang</b> untuk guna sampai duit masuk seterusnya?\n"
            "Contoh: <code>600</code>",
            parse_mode=HTML)
        return ASK_INCOME
    with db.connect() as c:
        deleted_at = db.trashed(c, user.id)
    if deleted_at is not None:
        await msg.reply_text(f"♻️ {restore_note(deleted_at)}\nNak guna semula data tu?",
                             reply_markup=RESTORE_KB)
    await msg.reply_text(
        f"Hai {esc(user.first_name)}! 👋 Saya <b>BakiBot</b>.\n"
        "Saya bantu you tahu berapa <b>baki duit makan & minyak</b> setiap hari, "
        "dan simpan apa yang tak dibelanja.\n\n"
        "Nak mula macam mana?\n"
        "🧪 <b>Cuba demo</b>: tengok semua feature guna data contoh. Tak perlu isi apa-apa.\n"
        "📝 <b>Set plan sebenar</b>: jawab 5 soalan pasal duit you (1 minit).",
        parse_mode=HTML, reply_markup=START_KB,
    )
    return ASK_MODE


START_KB = Kb([[Btn("🧪 Cuba demo dulu", callback_data="st:demo")],
               [Btn("📝 Set plan sebenar", callback_data="st:real")]])
FIRST_QUESTION = ("<b>1/5</b> Berapa duit you <b>ada sekarang</b> untuk guna sampai duit masuk seterusnya?\n"
                  "Kira duit dalam akaun & tangan (elaun/gaji yang dah masuk, semua sekali).\n"
                  "Contoh: <code>600</code>")


async def got_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    await q.edit_message_reply_markup(None)
    with db.connect() as c:
        existing = db.get_user(c, q.from_user.id)
    if q.data == "st:demo" and existing is not None and not existing["is_demo"]:
        await cmd_demo(update, context)  # an old /start button: ask before replacing real data
        return ConversationHandler.END
    context.user_data["plan"] = {}
    if q.data == "st:demo":
        await run_demo(q.message, context, q.from_user)
        return ConversationHandler.END
    await q.message.reply_text(
        "📝 Okay, jom set plan <b>sebenar</b> you. Isi nombor betul ya. "
        "(/batal untuk berhenti)\n\n" + FIRST_QUESTION, parse_mode=HTML)
    return ASK_INCOME


async def mode_typed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Pilih satu dulu 👇", reply_markup=START_KB)
    return ASK_MODE


async def _ask_number(update: Update, *, allow_zero: bool = False) -> float | None:
    text = update.message.text.strip().lower()
    value = 0.0 if allow_zero and text in ("0", "0.00", "rm0", "tiada") else parse_amount(text)
    if value is None:
        await update.message.reply_text("Hmm, taip nombor je ya. Contoh: 300")
    return value


def _baki_after_commit(p: dict) -> float:
    return round(p["income"] - p.get("commitments", 0.0), 2)


def _baki_after_save(p: dict) -> float:
    return round(_baki_after_commit(p) - p.get("saving_aim", 0.0), 2)


async def got_income(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = await _ask_number(update)
    if value is None:
        return ASK_INCOME
    context.user_data["plan"]["income"] = value
    await update.message.reply_text(
        f"✅ Duit ada sekarang: <b>{rm(value)}</b>\n\n"
        "<b>2/5</b> Duit masuk <b>seterusnya</b> hari bulan berapa? (1–31)\n"
        "Saya bahagi duit you ikut hari yang betul-betul tinggal sampai tarikh tu.\n"
        "Contoh: <code>25</code>", parse_mode=HTML)
    return ASK_PAYDAY


def days_until_payday(payday_day: int, today: date | None = None) -> tuple[int, date]:
    """Days from today until the next payday (today counts), and that date."""
    today = today or db.today()
    _, nxt = budget.cycle_bounds(today, payday_day)
    return (nxt - today).days, nxt


async def got_payday(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or not 1 <= int(text) <= 31:
        await update.message.reply_text("Taip hari bulan, 1 hingga 31. Contoh: 25")
        return ASK_PAYDAY
    p = context.user_data["plan"]
    days, nxt = days_until_payday(int(text))
    p.update(payday_day=int(text), days=days, items={}, waiting=None, commitments=0.0)
    await update.message.reply_text(
        f"✅ Duit masuk seterusnya: <b>{fmt_day(nxt)}</b>, <b>{days} hari</b> lagi\n\n"
        f"<b>3/5</b> Ada komitmen yang <b>masih kena bayar</b> sebelum {fmt_day(nxt)}? "
        "Tekan satu-satu, lepas tu tekan <b>Siap</b>.\n"
        f"Duit ada: <b>{rm(p['income'])}</b>. Saya tunjuk baki lepas setiap komitmen.\n"
        "Dah bayar semua / tiada? Tekan Siap terus.",
        parse_mode=HTML, reply_markup=commit_kb({}))
    return ASK_COMMIT


COMMITMENTS = {
    "sewa": "🏠 Sewa",
    "phone": "📱 Bil phone",
    "internet": "📶 Internet",
    "langganan": "🎵 Langganan",
    "family": "👨‍👩‍👧 Kirim family",
    "transport": "🚌 Transport",
    "ansuran": "💳 Ansuran",
    "lain": "➕ Lain-lain",
}


def commit_kb(items: dict[str, float]) -> Kb:
    def b(key: str) -> Btn:
        label = COMMITMENTS[key]
        if key in items:
            label = f"✓ {label} {money_label(items[key])}"
        return Btn(label, callback_data=f"cm:{key}")
    keys = list(COMMITMENTS)
    rows = [[b(keys[i]), b(keys[i + 1])] for i in range(0, len(keys), 2)]
    rows.append([Btn("✅ Siap", callback_data="cm:done"), Btn("⌨️ Taip total je", callback_data="cm:total")])
    return Kb(rows)


def commit_summary(p: dict) -> str:
    items = p["items"]
    baki = f"\nBaki lepas komitmen: <b>{rm(_baki_after_commit(p))}</b>"
    if not items:
        return ("Tiada komitmen." if not p.get("commitments") else
                f"Komitmen you: <b>{rm(p['commitments'])}</b> sebelum duit masuk") + baki
    parts = " · ".join(f"{COMMITMENTS[k]} {money_label(v)}" for k, v in items.items())
    return f"Komitmen you: <b>{rm(sum(items.values()))}</b> sebelum duit masuk\n{parts}{baki}"


def balance_line(p: dict) -> str:
    return (f"Duit ada {rm(p['income'])} − komitmen {rm(p.get('commitments', 0.0))} = "
            f"baki <b>{rm(_baki_after_commit(p))}</b>")


async def _ask_save(message, p: dict) -> int:
    await message.reply_text(
        f"<b>4/5</b> Nak simpan berapa sebelum duit masuk seterusnya ({p['days']} hari)?\n"
        f"Baki sekarang: <b>{rm(_baki_after_commit(p))}</b>, simpanan kena kurang dari ni "
        "supaya ada duit untuk makan.\n" + food_first_hint(p, _baki_after_commit(p), "simpanan + minyak") +
        "Contoh: <code>100</code> (0 kalau tak pasti)",
        parse_mode=HTML)
    return ASK_SAVE


async def got_commit_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    p = context.user_data["plan"]
    key = q.data.split(":")[1]
    if key == "done":
        await q.edit_message_reply_markup(None)
        if p["items"]:
            p["commitments"] = round(sum(p["items"].values()), 2)
        p["waiting"] = None
        await q.message.reply_text(commit_summary(p), parse_mode=HTML)
        return await _ask_save(q.message, p)
    p["waiting"] = key
    room = rm(p["income"] - sum(v for k, v in p["items"].items() if k != key))
    if key == "total":
        await q.message.reply_text(
            f"Taip total komitmen yang masih kena bayar sebelum duit masuk (kena bawah {room}). Contoh: <code>300</code>", parse_mode=HTML)
    else:
        await q.message.reply_text(f"{COMMITMENTS[key]}: berapa lagi kena bayar sebelum duit masuk? (baki boleh guna {room})")
    return ASK_COMMIT


async def got_commit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    p = context.user_data["plan"]
    value = await _ask_number(update, allow_zero=True)
    if value is None:
        return ASK_COMMIT
    key = p.get("waiting")
    if key is None and p["items"]:
        await update.message.reply_text("Tekan butang komitmen dulu, atau tekan ✅ Siap.",
                                        reply_markup=commit_kb(p["items"]))
        return ASK_COMMIT
    others = 0.0 if key in (None, "total") else sum(v for k, v in p["items"].items() if k != key)
    new_total = round(others + value, 2)
    if new_total >= p["income"]:
        label = "Total komitmen" if key in (None, "total") else COMMITMENTS[key]
        room = round(p["income"] - others, 2)
        await update.message.reply_text(
            f"❌ {label} {rm(value)} terlalu tinggi.\n"
            f"Total komitmen jadi <b>{rm(new_total)}</b>, lebih dari duit you ada <b>{rm(p['income'])}</b>.\n"
            f"Baki yang tinggal untuk ni: <b>{rm(room)}</b> je, dan kena tinggal sikit untuk makan.\n\n"
            f"Taip semula jumlah yang betul (0 untuk buang).\n"
            "Salah taip duit yang ada? Taip /plan untuk mula semula.",
            parse_mode=HTML)
        p["waiting"] = key if key is not None else "total"
        return ASK_COMMIT
    if key in (None, "total"):
        # A total typed straight away, or after "Taip total je".
        p.update(items={}, commitments=value, waiting=None)
        await update.message.reply_text(commit_summary(p), parse_mode=HTML)
        return await _ask_save(update.message, p)
    if value > 0:
        p["items"][key] = value
    else:
        p["items"].pop(key, None)
    p["waiting"] = None
    p["commitments"] = round(sum(p["items"].values()), 2)
    await update.message.reply_text(
        f"✅ {COMMITMENTS[key]} {rm(value)}\n{balance_line(p)}\nAda lagi? Kalau dah habis, tekan ✅ Siap.",
        parse_mode=HTML, reply_markup=commit_kb(p["items"]))
    return ASK_COMMIT


async def got_save(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = await _ask_number(update, allow_zero=True)
    if value is None:
        return ASK_SAVE
    p = context.user_data["plan"]
    room = _baki_after_commit(p)
    if value >= room:
        await update.message.reply_text(
            f"❌ Simpanan {rm(value)} terlalu tinggi.\n"
            f"Baki lepas komitmen cuma <b>{rm(room)}</b>, dan kena tinggal sikit untuk makan & minyak.\n\n"
            f"Taip semula jumlah simpanan, kurang dari {rm(room)}. (0 kalau tak pasti)",
            parse_mode=HTML)
        return ASK_SAVE
    p["saving_aim"] = value
    left = _baki_after_save(p)
    await update.message.reply_text(
        f"✅ Simpan {rm(value)}\n"
        f"Baki untuk makan & minyak: <b>{rm(left)}</b> untuk {p['days']} hari\n\n"
        "<b>5/5</b> Bajet minyak <b>seminggu</b>?\n"
        f"Kena bawah {rm(_max_fuel_weekly(left, p['days']))} seminggu supaya ada duit makan.\n"
        + food_first_hint(p, left, "minyak") +
        "Contoh: <code>40</code> (0 kalau tiada kenderaan)",
        parse_mode=HTML)
    return ASK_FUEL


async def got_fuel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = await _ask_number(update, allow_zero=True)
    if value is None:
        return ASK_FUEL
    p = context.user_data["plan"]
    left, days = _baki_after_save(p), p["days"]
    fuel = budget.fuel_for_days(value, days)
    if fuel >= left:
        await update.message.reply_text(
            f"❌ Minyak {rm(value)}/minggu × {days} hari = {rm(fuel)}, "
            f"habis semua baki <b>{rm(left)}</b> dan tak tinggal duit makan.\n\n"
            f"Taip semula bajet minyak seminggu, kurang dari {rm(_max_fuel_weekly(left, days))}.",
            parse_mode=HTML)
        return ASK_FUEL
    p["fuel_weekly"] = value
    return await _show_plan(update.effective_message, p)


async def _show_plan(message, p: dict) -> int:
    days = p["days"]
    s = budget.suggest_plan(p["income"], p["commitments"], p["saving_aim"], p["fuel_weekly"], days)
    sug = _round_down(s.daily_makan)
    p["suggested"] = sug
    p["food_left"] = s.left_for_makan
    lines = [
        "📋 <b>Plan you</b>",
        f"Duit ada sekarang: {rm(s.income)}",
        f"− Komitmen: {rm(s.commitments)}",
        f"− Simpanan: {rm(s.saving_aim)}",
        f"− Minyak ({rm(p['fuel_weekly'])}/minggu × {days} hari): {rm(s.fuel_month)}",
        f"= Untuk makan: <b>{rm(s.left_for_makan)}</b>",
        "",
        f"➗ {days} hari sampai duit masuk = cadangan <b>{rm(sug)}/hari</b>",
    ]
    rows = []
    fix = food_first(p) if sug < MIN_FOOD else None
    if fix:
        lines += ["", f"⚠️ <b>{rm(sug)}/hari tak cukup untuk makan.</b> Makan kena didahulukan, "
                  "simpanan & minyak boleh dikurangkan dulu.", "", "Cadangan saya (makan dulu):"]
        if fix["saving_aim"] != p["saving_aim"]:
            lines.append(f"• Simpanan {rm(p['saving_aim'])} → <b>{rm(fix['saving_aim'])}</b>")
        if fix["fuel_weekly"] != p["fuel_weekly"]:
            lines.append(f"• Minyak {rm(p['fuel_weekly'])} → <b>{rm(fix['fuel_weekly'])}</b>/minggu "
                         "(separuh je paling banyak, sebab you masih perlu bergerak)")
        lines.append(f"= Makan jadi <b>{rm(fix['daily'])}/hari</b>")
        if fix["daily"] < MIN_FOOD:
            lines.append(f"\nWalaupun lepas ubah ni, makan masih bawah {rm(MIN_FOOD)}/hari: komitmen "
                         "ambil sebahagian besar duit. Cuba semak komitmen yang boleh tangguh "
                         "(taip /plan), atau rekod duit tambahan nanti dengan /duitmasuk.")
        rows += [[Btn(f"✅ Guna cadangan: makan {money_label(fix['daily'])}/hari", callback_data="fix:food")],
                 [Btn("✏️ Ubah simpanan & minyak sendiri", callback_data="fix:redo")]]
        lines.append(f"\nAtau kekal plan asal: pilih atau taip bajet sehari (maksimum {rm(sug)}).")
    elif sug < MIN_FOOD:
        lines.append(f"\n⚠️ <b>{rm(sug)}/hari tak cukup untuk makan</b>, dan tiada simpanan atau minyak "
                     "untuk dikurangkan. Semak komitmen yang boleh tangguh (taip /plan), atau rekod duit "
                     "tambahan nanti dengan /duitmasuk.")
        lines.append("\nNak guna berapa sehari? Pilih atau taip sendiri (tak boleh lebih dari cadangan).")
    else:
        lines.append("\nNak guna berapa sehari? Pilih atau taip sendiri (tak boleh lebih dari cadangan).")
    if sug > 0:
        rows.append([Btn(money_label(o), callback_data=f"aim:{num(o)}") for o in aim_options(sug)])
    await message.reply_text("\n".join(lines), parse_mode=HTML, reply_markup=Kb(rows) if rows else None)
    return ASK_AIM


MIN_FOOD = 10.0  # a food budget a day below this isn't realistic, so food comes before saving and fuel


def _ceil_cent(x: float) -> float:
    return math.ceil(round(x * 100, 6)) / 100


def food_first(p: dict) -> dict | None:
    """Cut saving first, then up to half the fuel, until food reaches MIN_FOOD a day.

    None when there's nothing to cut."""
    days = p["days"]
    s = budget.suggest_plan(p["income"], p["commitments"], p["saving_aim"], p["fuel_weekly"], days)
    need = _ceil_cent(MIN_FOOD * days - s.left_for_makan)
    if need <= 0 or (p["saving_aim"] <= 0 and p["fuel_weekly"] <= 0):
        return None
    cut_save = min(p["saving_aim"], need)
    saving = round(p["saving_aim"] - cut_save, 2)
    need = round(need - cut_save, 2)
    fuel_weekly = p["fuel_weekly"]
    if need > 0 and fuel_weekly > 0:
        fuel_total = budget.fuel_for_days(fuel_weekly, days)
        keep = max(fuel_total / 2, fuel_total - need)
        fuel_weekly = max(_ceil_cent(fuel_weekly / 2), _round_down(keep / days * 7))
    new = budget.suggest_plan(p["income"], p["commitments"], saving, fuel_weekly, days)
    return {"saving_aim": saving, "fuel_weekly": fuel_weekly, "daily": _round_down(new.daily_makan)}


def food_first_hint(p: dict, room: float, what: str) -> str:
    food = MIN_FOOD * p["days"]
    if room - food <= 0:
        return (f"💡 Makan paling kurang {rm(MIN_FOOD)}/hari × {p['days']} hari = {rm(food)}, dan baki dah "
                f"kurang dari tu: "
                + ("elok simpanan 0 dulu.\n" if what != "minyak" else "jadi minyak sikit yang boleh je.\n"))
    return (f"💡 Supaya makan cukup ({rm(MIN_FOOD)}/hari), {what} elok tak lebih {rm(room - food)}"
            + (f" (≈ {rm(_round_down((room - food) / p['days'] * 7))}/minggu)" if what == "minyak" else "")
            + ".\n")


async def got_fix(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    p = context.user_data.get("plan", {})
    fix = food_first(p) if "fuel_weekly" in p else None
    if fix is None:
        await q.answer("Butang ni dah lama. Taip bajet makan sehari 🙂")
        return ASK_AIM
    await q.answer()
    await q.edit_message_reply_markup(None)
    if q.data == "fix:redo":
        return await _ask_save(q.message, p)
    p.update(saving_aim=fix["saving_aim"], fuel_weekly=fix["fuel_weekly"])
    return await _show_plan(q.message, p)


def _round_down(x: float) -> float:
    """Cents, rounded down, so a suggested amount never goes over the money left."""
    return int(x * 100 + 1e-6) / 100


def _max_fuel_weekly(left: float, days: int) -> float:
    return _round_down(left / days * 7)


def aim_options(sug: float) -> list[float]:
    """Up to three daily amounts to pick from, none above the suggestion."""
    opts = {sug}
    for cut in (0, 2, 5):
        if int(sug) - cut >= 1:
            opts.add(float(int(sug) - cut))
    return sorted(opts, reverse=True)[:3]


async def got_aim_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    value = parse_amount(update.message.text)
    if value is None:
        await update.message.reply_text("Taip bajet makan sehari. Contoh: 20")
        return ASK_AIM
    p = context.user_data.get("plan", {})
    sug = p.get("suggested")
    days = p.get("days", 30)
    if sug is not None and value > sug + 0.005:
        await update.message.reply_text(
            f"❌ {rm(value)}/hari × {days} hari = {rm(value * days)}, lebih dari duit makan you "
            f"<b>{rm(p.get('food_left', sug * days))}</b>.\n\nTaip semula, maksimum <b>{rm(sug)}</b>/hari.",
            parse_mode=HTML)
        return ASK_AIM
    return await _finish_onboarding(update, context, value)


async def got_aim_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    value = float(q.data.split(":")[1])
    sug = context.user_data.get("plan", {}).get("suggested")
    if sug is None or value > sug + 0.005:  # an old button from another plan
        await q.answer("Butang ni dah lama. Taip bajet makan sehari 🙂")
        return ASK_AIM
    await q.answer()
    return await _finish_onboarding(update, context, value)


async def _finish_onboarding(update: Update, context: ContextTypes.DEFAULT_TYPE, aim: float) -> int:
    p = context.user_data.get("plan", {})
    tg = update.effective_user
    chat_id = update.effective_chat.id
    with db.connect() as c:
        existing = db.get_user(c, tg.id)
        if existing is not None:
            service.snapshot(c, existing)  # close the days before today under the old plan
        fields = dict(
            chat_id=chat_id, name=tg.first_name or "", income=p["income"],
            payday_day=p["payday_day"], commitments=p["commitments"],
            commitment_items=json.dumps(p.get("items") or {}),
            saving_aim=p["saving_aim"], fuel_weekly=p["fuel_weekly"], daily_aim=aim,
        )
        today = db.today()
        fields["plan_start"] = today.isoformat()  # the money they have now is spread from today
        if existing is None:
            fields.update(
                floor=config.DEFAULT_FLOOR,
                lunch_time=config.DEFAULT_LUNCH.strftime("%H:%M"),
                dinner_time=config.DEFAULT_DINNER.strftime("%H:%M"),
                recap_time=config.DEFAULT_RECAP.strftime("%H:%M"),
                first_day=today.isoformat(), last_closed=None,
            )
        db.save_user(c, tg.id, **fields)
        service.set_plan_simpanan(c, tg.id, existing, p["payday_day"], p["saving_aim"], today)
        db.log_event(c, tg.id, "plan_set", aim=aim, suggested=p.get("suggested"),
                     commitment_items=p.get("items") or {}, **{
            k: p[k] for k in ("income", "commitments", "saving_aim", "fuel_weekly", "payday_day")})
        user = db.get_user(c, tg.id)
    schedule_user(context.application, user)
    days = p.get("days", 30)
    saved_extra = max(0.0, p.get("food_left", p.get("suggested", aim) * days) - aim * days)
    extra = f"\n💡 ±{rm(saved_extra)} extra boleh masuk tabung." if saved_extra >= 1 else ""
    await update.effective_message.reply_text(
        f"✅ <b>Plan siap!</b> Makan <b>{rm(aim)}/hari</b> · Minyak <b>{rm(p['fuel_weekly'])}/minggu</b>{extra}\n\n"
        "Lepas bayar, tekan 🍛 / ⛽ / 📦 kat bawah 👇\n" + short_reminder_line(user),
        parse_mode=HTML, reply_markup=LOG_KB)
    context.user_data.pop("plan", None)
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("plan", None)
    with db.connect() as c:
        existing = db.get_user(c, update.effective_user.id)
    await update.message.reply_text(
        "Okay, dibatalkan. Plan lama kekal 👍" if existing else
        "Okay, dibatalkan. Taip /start bila nak mula semula.",
        reply_markup=LOG_KB if existing else None)
    return ConversationHandler.END


# The buttons that always sit under the message box: logging on top, the rest below.
LOG_BUTTONS = {"🍛 Makan": MAKAN, "⛽ Minyak": MINYAK, "📦 Lain": LAIN}
MENU_BUTTONS = {"📊 Baki": "baki", "💰 Tabung": "tabung", "☰ Menu": "menu"}
OLD_BUTTONS = {"\U0001F437 Tabung": "tabung"}  # keyboards sent before the icon changed (pig face)
LOG_KB = ReplyKeyboardMarkup([[KeyboardButton(t) for t in LOG_BUTTONS],
                              [KeyboardButton(t) for t in MENU_BUTTONS]], resize_keyboard=True,
                             is_persistent=True, input_field_placeholder="Tekan butang kat bawah 👇")
HOW_TO_LOG = "Lepas bayar, tekan <b>🍛 Makan</b>, <b>⛽ Minyak</b> atau <b>📦 Lain</b> kat bawah, pilih jumlah. Siap! 👇"


def reminder_line(user) -> str:
    """Only the reminders still to come today, so a user who joins at 9pm isn't told about lunch."""
    now = db.now().strftime("%H:%M")
    names = db.reminder_labels(user)
    later = [f"{esc(names[t])} ({t})" if t in names else f"makan {meal_word(t)} ({t})"
             for t in db.meal_reminders(user) if t > now]
    asks = f"tanya {' dan '.join(later)}" if later else ""
    recap = f"hantar ringkasan pukul {user['recap_time']}" if user["recap_time"] > now else ""
    parts = [p for p in (asks, recap) if p]
    if not parts:
        return "Esok saya akan tanya waktu makan & hantar ringkasan malam."
    return "Hari ni saya akan " + ", lepas tu ".join(parts) + "."


def short_reminder_line(user) -> str:
    now = db.now().strftime("%H:%M")
    names = db.reminder_labels(user)
    later = [f"{t} {esc(names.get(t) or 'makan ' + meal_word(t))}" for t in db.meal_reminders(user) if t > now]
    if user["recap_time"] > now:
        later.append(f"{user['recap_time']} ringkasan")
    return f"⏰ Peringatan hari ni: {', '.join(later)}" if later else "⏰ Esok saya ingatkan waktu makan."


def usage_text(user) -> str:
    return f"{HOW_TO_LOG}\n\n{reminder_line(user)}\nFeature lain semua dalam <b>☰ Menu</b> kat bawah."


def menu_kb() -> Kb:
    rows = [
        [Btn("📊 Baki hari ni", callback_data="mn:baki"), Btn("📋 Belanja hari ni", callback_data="mn:hari")],
        [Btn("↩️ Padam rekod terakhir", callback_data="mn:undo"), Btn("💰 Tabung", callback_data="mn:tabung")],
        [Btn("💰 Ada duit masuk", callback_data="mn:duitmasuk"), Btn("📝 Ubah plan", callback_data="mn:plan")],
        [Btn("👥 Geng Jimat", callback_data="mn:geng"), Btn("🧪 Cuba demo", callback_data="mn:demo")],
    ]
    if config.WEB_URL:
        rows.append([Btn("📊 Buka dashboard", web_app=WebAppInfo(url=config.WEB_URL))])
    rows.append([Btn("⚙️ Data & akaun", callback_data="mn:akaun")])  # delete sits one step away
    return Kb(rows)


def help_text() -> str:
    return ("<b>BakiBot</b> 💰\n" + HOW_TO_LOG +
            "\n\n<b>☰ Menu</b>: tekan apa you nak 👇")


async def send_help(message) -> None:
    # The first reply refreshes the buttons under the message box; the second holds the menu.
    await message.reply_text(HOW_TO_LOG, parse_mode=HTML, reply_markup=LOG_KB)
    await message.reply_text("<b>☰ Menu</b>: tekan apa you nak 👇", parse_mode=HTML, reply_markup=menu_kb())


# Helpers ---------------------------------------------------------------------------------

def _need_user(c, tg_id):
    return db.get_user(c, tg_id)


def baki_lines(snap: budget.Snapshot) -> list[str]:
    lines = [
        f"Baki makan hari ni: <b>{rm(snap.baki_today)}</b> (bajet {rm(snap.today_budget)})"
        if snap.baki_today >= 0 else
        f"Makan hari ni: <b>terlebih {rm(snap.over_today)}</b> (bajet {rm(snap.today_budget)})",
    ]
    if snap.fuel_limit > 0:
        if snap.fuel_baki >= 0:
            lines.append(f"Baki minyak minggu ni: <b>{rm(snap.fuel_baki)}</b>")
        else:
            lines.append(f"Minyak minggu ni: <b>terlebih {rm(-snap.fuel_baki)}</b>")
    lines.append(f"💰 Tabung Goal: <b>{rm(snap.tabung)}</b>")
    return lines


def warning_lines(snap: budget.Snapshot, floor: float) -> tuple[list[str], Kb | None]:
    lines: list[str] = []
    kb = None
    if snap.baki_today < 0 and snap.days_left > 1:
        lines.append(
            f"\n⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi "
            f"<b>{rm(snap.tomorrow_budget)}/hari</b> supaya cukup sampai {fmt_day(snap.next_payday)}.")
        if snap.tomorrow_budget < min(floor, snap.daily_aim / 2):
            lines.append(f"🚨 Itu bawah minimum you ({rm(min(floor, snap.daily_aim / 2))}/hari).")
            if snap.tabung > 0:
                kb = Kb([[Btn(f"💰 Guna tabung {rm(snap.tabung)}", callback_data=f"tb:{snap.tabung:.2f}")]])
            else:
                lines.append("Tips: masak sendiri atau bawa bekal beberapa hari 🍱")
    elif snap.today_budget > 0 and 0 <= snap.baki_today < 0.2 * snap.today_budget:
        lines.append("\nHati-hati, baki makan hari ni tinggal sikit je 👀")
    if snap.fuel_limit > 0 and snap.fuel_baki < 0:
        lines.append("⛽ Bajet minyak minggu ni dah lebih.")
    return lines, kb


def category_kb(txn_id: int, current: str) -> list[list[Btn]]:
    return [[Btn(f"Tukar {CATEGORY_LABEL[cat]}", callback_data=f"cat:{txn_id}:{cat}")
             for cat in CATEGORIES if cat != current],
            [Btn("➕ Tambah lagi", callback_data="tx:add"), Btn("↩️ Undo", callback_data=f"tx:undo:{txn_id}")]]


async def record_and_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, amount: float,
                           category: str, merchant: str, source: str) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        txn_id = db.add_txn(c, tg_id, amount, category, merchant, source)
        db.log_event(c, tg_id, "log", source=source, category=category, amount=amount)
        snap = service.snapshot(c, user)
    title = f"✅ <b>{rm(amount)}</b>" + (f" · {esc(merchant)}" if merchant else "")
    lines = [title, CATEGORY_LABEL[category], "", *baki_lines(snap)]
    warn, warn_kb = warning_lines(snap, user["floor"])
    lines += warn
    rows = category_kb(txn_id, category)
    if warn_kb:
        rows += warn_kb.inline_keyboard
    if config.WEB_URL and not user["is_demo"]:
        with db.connect() as c:
            first = c.execute("SELECT 1 FROM events WHERE tg_id=? AND type='dashboard_intro'",
                              (tg_id,)).fetchone() is None
            if first:  # told once, on their first record, when there's something to see
                db.log_event(c, tg_id, "dashboard_intro")
        if first:
            lines += ["", "📊 <b>Tahu tak?</b> Rekod ni pun masuk dashboard you: graf, sejarah & tabung "
                          "dalam satu skrin. Buka bila-bila dengan butang <b>Dashboard</b> atau /web."]
            rows = [*rows, [Btn("📊 Buka dashboard", web_app=WebAppInfo(url=config.WEB_URL))]]
    await update.effective_message.reply_text("\n".join(lines), parse_mode=HTML, reply_markup=Kb(rows))


def habit_amounts(c, tg_id: int, category: str = MAKAN, n: int = 3) -> list[float]:
    since = db.today() - timedelta(days=30)
    amounts = [a for _, a in db.amounts_by_day(c, tg_id, category, since)]
    common = [a for a, _ in Counter(amounts).most_common(n)]
    defaults = [5.0, 8.0, 12.0] if category == MAKAN else [10.0, 20.0, 30.0]
    for d in defaults:
        if len(common) >= n:
            break
        if d not in common:
            common.append(d)
    return sorted(common[:n])


def num(a: float) -> str:
    """An amount for button data: "6.5", "12", never "1e+06"."""
    return f"{a:.2f}".rstrip("0").rstrip(".")


def money_label(a: float) -> str:
    return f"RM{a:g}" if a == int(a) else f"RM{a:.2f}"


async def ask(message, text: str, hint: str) -> None:
    """Ask for a typed answer. The grey hint shows inside the empty message box."""
    await message.reply_text(text + "\n<i>(/batal untuk batal)</i>", parse_mode=HTML,
                             reply_markup=ForceReply(input_field_placeholder=hint[:64]))




# Logging by text ---------------------------------------------------------------

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
    if user is None:
        await update.message.reply_text("Hai! Taip /start dulu untuk set plan 🙂")
        return
    if update.message.text in LOG_BUTTONS:
        context.user_data.pop("await", None)
        await send_amount_picker(update.message, tg_id, LOG_BUTTONS[update.message.text])
        return
    action = MENU_BUTTONS.get(update.message.text) or OLD_BUTTONS.get(update.message.text)
    if action:
        context.user_data.pop("await", None)
        if update.message.text in OLD_BUTTONS:  # swap in the new keyboard
            await update.message.reply_text("Butang dah dikemas kini 👇", reply_markup=LOG_KB)
        await MENU_ACTIONS[action](update, context)
        return
    pending = context.user_data.get("await")
    if pending:
        await handle_pending(update, context, pending)
        return
    entry = parse_log(update.message.text)
    if entry is None:
        await update.message.reply_text("Tak faham 😅 " + HOW_TO_LOG, parse_mode=HTML, reply_markup=LOG_KB)
        return
    await record_and_reply(update, context, entry.amount, entry.category, entry.note, "text")


async def handle_pending(update: Update, context: ContextTypes.DEFAULT_TYPE, pending: dict) -> None:
    kind = pending["kind"]
    text = update.message.text.strip()
    if kind in ("checkin", "forgot"):
        entry = parse_log(text) if kind == "forgot" else None
        amount = entry.amount if entry else parse_amount(text)
        if amount is None:
            await ask(update.message, "Taip jumlah je ya 🙂", "cth: 12.50")
            return
        context.user_data.pop("await", None)
        merchant = entry.note if entry else ""
        category = pending.get("category") or (entry.category if entry else MAKAN)
        await record_and_reply(update, context, amount, category, merchant, pending.get("source", kind))
        return
    if kind == "income_amount":
        amount = parse_amount(text)
        if amount is None:
            await ask(update.message, "Taip jumlah je ya 🙂", "cth: 200")
            return
        context.user_data.pop("await", None)
        await income_amount_received(update, context, pending["income_kind"], amount)
        return
    if kind == "review_note":
        context.user_data.pop("await", None)
        tg_id = update.effective_user.id
        with db.connect() as c:
            review = db.get_review(c, tg_id, pending["review_id"])
            if review is None:
                return
            review = service.answer_review(c, tg_id, review, reason="lain", note=text)
        await send_review_step(update.effective_message, review)
        return
    if kind == "add":
        cat = pending.get("category") or MAKAN
        entry = parse_log(text)
        if entry is None:
            await ask(update.message, "Taip nombor je ya 🙂", "cth: 8.50")
            return
        context.user_data.pop("await", None)
        # "m 20" typed here still counts as minyak; a plain number uses the category they picked
        await record_and_reply(update, context, entry.amount, entry.category if entry.category != MAKAN else cat,
                               entry.note, "text")
        return
    if kind == "geng_code":
        code = "".join(ch for ch in text if ch.isalnum())
        if len(code) != 6:
            await ask(update.message, "Kod geng ada 6 huruf. Cuba lagi.", "cth: K7M2QX")
            return
        context.user_data.pop("await", None)
        await geng_join_reply(update.message, update.effective_user.id, code)
        return
    if kind == "geng_name":
        if not text:
            await update.message.reply_text("Taip nama geng (atau /batal)")
            return
        context.user_data.pop("await", None)
        await geng_name_received(update, context, text)
        return
    context.user_data.pop("await", None)


async def cancel_pending(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("await", None)
    await update.message.reply_text("Okay, dibatalkan 👍")


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HOW_TO_LOG, parse_mode=HTML, reply_markup=LOG_KB)


async def on_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    _, txn_id, cat = q.data.split(":")
    tg_id = update.effective_user.id
    with db.connect() as c:
        txn = db.get_txn(c, tg_id, int(txn_id))
        if txn is None:
            await q.answer("Rekod ni dah tiada.")
            return
        db.set_category(c, tg_id, int(txn_id), cat)
        db.log_event(c, tg_id, "category_change", txn=int(txn_id), to=cat, frm=txn["category"])
        user = db.get_user(c, tg_id)
        snap = service.snapshot(c, user)
    await q.answer("Ditukar ✅")
    merchant = f" · {esc(txn['merchant'])}" if txn["merchant"] else ""
    lines = [f"✅ <b>{rm(txn['amount'])}</b>{merchant}", CATEGORY_LABEL[cat], "", *baki_lines(snap)]
    await q.edit_message_text("\n".join(lines), parse_mode=HTML,
                              reply_markup=Kb(category_kb(int(txn_id), cat)))


def amount_picker(tg_id: int, cat: str, back: bool = False) -> tuple[str, Kb]:
    with db.connect() as c:
        amounts = habit_amounts(c, tg_id, cat)
    last = [Btn("✍️ Jumlah lain", callback_data=f"tx:type:{cat}")]
    if back:
        last.append(Btn("↩️ Balik", callback_data="tx:add"))
    kb = Kb([[Btn(money_label(a), callback_data=f"tx:amt:{cat}:{num(a)}") for a in amounts], last])
    return f"➕ {CATEGORY_LABEL[cat]}, berapa?", kb


async def send_amount_picker(message, tg_id: int, cat: str) -> None:
    text, kb = amount_picker(tg_id, cat)
    await message.reply_text(text, reply_markup=kb)


async def on_txn_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Buttons under each logged expense: add another one, or undo this one."""
    q = update.callback_query
    parts = q.data.split(":")
    tg_id = update.effective_user.id
    action = parts[1]
    if action in ("add", "cat", "amt", "type", "cancel"):
        await q.answer()
    if action == "add":
        kb = Kb([[Btn(CATEGORY_LABEL[cat], callback_data=f"tx:cat:{cat}") for cat in CATEGORIES],
                 [Btn("✖️ Batal", callback_data="tx:cancel")]])
        if q.message.text and q.message.text.startswith("➕"):
            await q.edit_message_text("➕ Nak tambah apa?", reply_markup=kb)
        else:
            await q.message.reply_text("➕ Nak tambah apa?", reply_markup=kb)
        return
    if action == "cancel":
        await q.edit_message_text("Okay 👍")
        return
    if action == "cat":
        text, kb = amount_picker(tg_id, parts[2], back=q.message.text.startswith("➕"))
        await q.edit_message_text(text, reply_markup=kb)
        return
    if action == "amt":
        cat, amount = parts[2], float(parts[3])
        await q.edit_message_text(f"➕ {CATEGORY_LABEL[cat]} {money_label(amount)}")
        await record_and_reply(update, context, amount, cat, "", "button")
        return
    if action == "type":
        cat = parts[2]
        context.user_data["await"] = {"kind": "add", "category": cat}
        await q.edit_message_text(f"➕ {CATEGORY_LABEL[cat]}")
        await ask(q.message, f"{CATEGORY_LABEL[cat]}: taip jumlah.", "cth: 8.50")
        return
    with db.connect() as c:
        txn = db.get_txn(c, tg_id, int(parts[2]))
        if txn is None or not db.delete_txn(c, tg_id, txn["id"]):
            await q.answer("Dah dipadam.")
            await q.edit_message_reply_markup(None)
            return
        db.log_event(c, tg_id, "undo", txn=txn["id"], source="button")
        snap = service.snapshot(c, db.get_user(c, tg_id))
    await q.answer("Dipadam 🗑")
    what = esc(txn["merchant"]) or CATEGORY_LABEL[txn["category"]]
    await q.edit_message_text(f"🗑 <s>{rm(txn['amount'])}</s> {what} dipadam\n\n" + "\n".join(baki_lines(snap)),
                              parse_mode=HTML)


# Commands ------------------------------------------------------------------------------

async def cmd_baki(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    with db.connect() as c:
        user = db.get_user(c, update.effective_user.id)
        if user is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
        snap = service.snapshot(c, user)
        streak = service.current_streak(c, user["tg_id"])
    lines = baki_lines(snap)
    lines.append(f"📅 Payday {fmt_day(snap.next_payday)}: {snap.days_left} hari lagi")
    if streak:
        lines.append(f"🔥 Streak {streak} hari bawah bajet")
    if snap.today_budget < snap.daily_aim - 0.01:
        lines.append(f"\nBajet hari ni bawah aim you ({rm(snap.daily_aim)}) sebab terlebih sebelum ni.")
    elif snap.today_budget > snap.daily_aim + 0.01 and snap.baki_today >= 0:
        lines.append(f"\nBajet hari ni atas aim you ({rm(snap.daily_aim)}) 🎉")
    warn, kb = warning_lines(snap, user["floor"])
    await update.effective_message.reply_text("\n".join(lines + warn), parse_mode=HTML, reply_markup=kb)


async def cmd_hari(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        if db.get_user(c, tg_id) is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
        rows = db.txns_on(c, tg_id, db.today())
    if not rows:
        await update.effective_message.reply_text("Belum ada belanja hari ni 🙂")
        return
    await update.effective_message.reply_text("<b>Hari ni</b>\n" + txn_list(rows), parse_mode=HTML)


def txn_list(rows) -> str:
    icons = {MAKAN: "🍛", MINYAK: "⛽", LAIN: "📦"}
    out = []
    for r in rows:
        t = datetime.fromisoformat(r["ts"]).strftime("%H:%M")
        name = esc(r["merchant"]) or r["category"].capitalize()
        out.append(f"{icons.get(r['category'], '•')} {t} {name}: <b>{rm(r['amount'])}</b>")
    return "\n".join(out)


async def cmd_undo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None:
            return
        row = db.delete_last_txn(c, tg_id)
        if row is None:
            await update.effective_message.reply_text("Tiada apa nak dipadam.")
            return
        db.log_event(c, tg_id, "undo", txn=row["id"])
        snap = service.snapshot(c, user)
    await update.effective_message.reply_text(
        f"🗑 Dipadam: {rm(row['amount'])} {esc(row['merchant']) or CATEGORY_LABEL[row['category']]}\n\n" + "\n".join(baki_lines(snap)),
        parse_mode=HTML)


async def cmd_tabung(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
        snap = service.snapshot(c, user)
        saved_cycle = sum(a for d, a in db.saved_by_day(c, tg_id).items() if d >= snap.cycle_start)
        simpanan = db.simpanan_total(c, tg_id)
    goal = ""
    if user["goal_target"] > 0:
        pct = min(100, round(snap.tabung / user["goal_target"] * 100))
        goal = f" ({pct}% dari goal {esc(user['goal_name'] or 'you')} {rm(user['goal_target'])})"
    plan = (f"Masuk {rm(user['saving_aim'])} setiap kali duit masuk, ikut plan you."
            if user["saving_aim"] > 0 else "Plan you takde simpanan. Tukar dalam 📝 Ubah plan.")
    await update.effective_message.reply_text(
        f"🎯 <b>Tabung Goal: {rm(snap.tabung)}</b>{goal}\n"
        f"Baki bajet makan yang tak dibelanja masuk sini setiap malam. Bulan ni: +{rm(saved_cycle)}\n\n"
        f"🏦 <b>Tabung Simpanan: {rm(simpanan)}</b>\n{plan}\n\n"
        "Duit sebenar kekal dalam akaun you, ini cuma kiraan.", parse_mode=HTML)


async def cmd_akaun(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    kb = Kb([[Btn("◀️ Kembali ke menu", callback_data="mn:menu")],
             [Btn("🗑 Padam semua data", callback_data="mn:padam")]])
    await update.effective_message.reply_text(
        "⚙️ <b>Data & akaun</b>\n\nData you disimpan untuk kira baki dan tabung je, tak dikongsi.\n"
        "Nak ubah plan atau peringatan? Guna 📝 Ubah plan, atau Setting dalam dashboard.",
        parse_mode=HTML, reply_markup=kb)


async def cmd_padam(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None:
            await update.effective_message.reply_text("Tiada data untuk dipadam. Taip /start untuk mula 🙂")
            return
        n_txn = c.execute("SELECT COUNT(*) FROM txns WHERE tg_id=?", (tg_id,)).fetchone()[0]
        tabung = service.snapshot(c, user).tabung
    what = (f"<b>{n_txn}</b> rekod belanja, tabung <b>{rm(tabung)}</b>, plan & geng you"
            if not user["is_demo"] else "data demo")
    kb = Kb([[Btn("Tak jadi, simpan data", callback_data="del:no")],
             [Btn("🗑 Ya, padam semua", callback_data="del:yes")]])
    note = ("" if user["is_demo"] else
            f"\n\nTersilap tekan nanti? Data boleh dipulihkan dalam {db.TRASH_DAYS} hari.")
    await update.effective_message.reply_text(f"⚠️ Padam {what}?{note}", parse_mode=HTML, reply_markup=kb)


RESTORE_KB = Kb([[Btn("♻️ Pulihkan data saya", callback_data="del:restore")]])


def restore_note(deleted_at) -> str:
    until = (deleted_at + timedelta(days=db.TRASH_DAYS)).date()
    return f"Data lama you (dipadam {fmt_day(deleted_at.date())}) masih boleh dipulihkan sampai {fmt_day(until)}."


async def on_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    if q.data == "del:restore":
        await restore_data(update, context)
        return
    if q.data != "del:yes":
        await q.edit_message_text("Okay, data kekal 👍")
        return
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        was_demo = bool(user and user["is_demo"])
        db.delete_user_data(c, tg_id, keep_copy=True)
        deleted_at = db.trashed(c, tg_id)
    unschedule_user(context.application, tg_id)
    context.user_data.clear()
    if deleted_at is None:  # demo data: nothing kept
        await q.edit_message_text("Semua data dipadam. Taip /start kalau nak guna semula.")
        return
    if was_demo:  # the real data they had before trying the demo
        await q.edit_message_text(
            f"🗑 Data demo dipadam.\n\n♻️ {restore_note(deleted_at)}\n\nAtau taip /start untuk mula baru.",
            reply_markup=RESTORE_KB)
        return
    await q.edit_message_text(
        f"🗑 Semua data dipadam, dan peringatan dihentikan.\n\nTersilap tekan? {restore_note(deleted_at)} "
        f"Lepas tu ia dipadam terus.\n\nTaip /start kalau nak mula baru.", reply_markup=RESTORE_KB)


async def restore_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg, tg_id = update.effective_message, update.effective_user.id
    if update.callback_query:
        await update.callback_query.edit_message_reply_markup(None)
    with db.connect() as c:
        ok = db.restore_user_data(c, tg_id)
        user = db.get_user(c, tg_id)
        if ok:
            db.log_event(c, tg_id, "restored")
    if not ok:
        await msg.reply_text("Data lama dah tak boleh dipulihkan (lebih 7 hari, atau you dah set plan baru).")
        return ConversationHandler.END
    context.user_data.clear()
    schedule_user(context.application, user)
    await msg.reply_text("♻️ <b>Data you dah dipulihkan!</b> Plan, belanja & tabung semua kembali.\n\n"
                         + usage_text(user), parse_mode=HTML, reply_markup=LOG_KB)
    return ConversationHandler.END


async def purge_trash_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    with db.connect() as c:
        db.purge_trash(c)


def dashboard_kb(tg_id: int) -> Kb:
    from .web import login_url
    return Kb([
        [Btn("📊 Buka dashboard", web_app=WebAppInfo(url=config.WEB_URL))],
        [Btn("🌐 Buka di browser / laptop", url=login_url(tg_id))],
    ])


DASHBOARD_FEATURES = (
    "• 🏠 Baki hari ni & berapa hari lagi sampai duit masuk\n"
    "• 📈 Graf belanja: makan, minyak, lain, ikut hari & minggu\n"
    "• 📜 Sejarah semua belanja (boleh edit / padam)\n"
    "• 💰 Tabung & 👥 Geng Jimat\n"
    "• ⏰ Setting: tukar bajet makan, minyak & masa peringatan"
)


async def cmd_web(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not config.WEB_URL:
        await update.effective_message.reply_text("🌐 Web dashboard akan datang tak lama lagi!")
        return
    from .web import LINK_DAYS
    await update.effective_message.reply_text(
        f"📊 <b>Dashboard BakiBot</b>\n{DASHBOARD_FEATURES}\n\nButang pertama buka terus dalam Telegram. "
        "Butang kedua untuk browser biasa; link tu peribadi, jangan kongsi ya. "
        f"Ia kekal aktif selagi you guna BakiBot, dan tamat kalau tak guna langsung {LINK_DAYS} hari.",
        parse_mode=HTML, reply_markup=dashboard_kb(update.effective_user.id))


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_help(update.effective_message)


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text("<b>☰ Menu</b>: tekan apa you nak 👇", parse_mode=HTML,
                                              reply_markup=menu_kb())


async def menu_undo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Undo from a button asks first, since a stray tap is easy."""
    tg_id = update.effective_user.id
    with db.connect() as c:
        if db.get_user(c, tg_id) is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
        row = db.last_txn(c, tg_id)
    if row is None:
        await update.effective_message.reply_text("Tiada apa nak dipadam.")
        return
    what = esc(row["merchant"]) or CATEGORY_LABEL[row["category"]]
    kb = Kb([[Btn("🗑 Ya, padam", callback_data=f"tx:undo:{row['id']}"), Btn("Tak jadi", callback_data="tx:cancel")]])
    await update.effective_message.reply_text(
        f"Padam rekod terakhir: <b>{rm(row['amount'])}</b> {what}?", parse_mode=HTML, reply_markup=kb)


async def on_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    context.user_data.pop("await", None)
    action = MENU_ACTIONS.get(q.data.split(":")[1])
    if action:
        await action(update, context)


MENU_ACTIONS = {
    "baki": cmd_baki, "hari": cmd_hari, "undo": menu_undo, "tabung": cmd_tabung,
    "duitmasuk": lambda u, c: cmd_duitmasuk(u, c), "geng": lambda u, c: cmd_geng(u, c), "demo": lambda u, c: cmd_demo(u, c),
    "padam": cmd_padam, "menu": cmd_menu, "akaun": lambda u, c: cmd_akaun(u, c),
}


# Geng Jimat (savings circles) -------------------------------------------------------------

GENG_JOIN_MSG = {
    "notfound": "Kod tu tak jumpa 🤔 Semak semula dengan kawan you.",
    "already": "You dah ada dalam geng <b>{name}</b> 🙂",
    "full": "Maksimum 10 geng je. Keluar satu dulu kalau nak join yang baru.",
}


GENG_STATUS = {"on_track": "✅", "slightly_over": "🟡", "over": "⚠️"}
MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def geng_cheer_line(g: dict) -> str:
    """One line to keep the circle going."""
    you = next((m for m in g["members"] if m["you"]), None)
    behind = [m["name"] for m in g["members"] if not m["you"] and not m["under_today"]]
    if g["on_track"] == g["total"]:
        return "🎉 Semua on track hari ni! Jaga streak sama-sama 🔥"
    if you and not you["under_today"]:
        return "💪 Hari ni terlebih sikit, takpe. Esok mula fresh, geng you ada dengan you!"
    return f"👏 {', '.join(behind[:2])} perlukan semangat hari ni. Tekan Cheer!"


def geng_text(circles: list[dict]) -> str:
    if not circles:
        return ("👥 <b>Geng Jimat</b>\n\nBerjimat lagi senang bila ada geng 💪\n"
                "Join geng kawan guna kod dia, atau buat geng sendiri. Lawan streak, "
                "cari juara minggu, dan cheer kawan yang tengah struggle.\n\n"
                "Kawan cuma nampak streak & on track hari ni, bukan jumlah duit.")
    lines = ["👥 <b>Geng Jimat</b>"]
    for g in circles:
        lines.append(f"\n<b>{esc(g['name'])}</b> · kod <code>{g['code']}</code>")
        bar = "🟩" * g["on_track"] + "⬜" * (g["total"] - g["on_track"])
        lines.append(f"{bar} {g['on_track']}/{g['total']} on track hari ni")
        if g["last_week_winner"]:
            lines.append(f"🏆 Juara minggu lepas: <b>{esc(g['last_week_winner'])}</b>")
        if g["saved_week"] is not None:
            lines.append(f"💰 Tabung geng minggu ni: <b>{rm(g['saved_week'])}</b>")
        lines.append("")
        for m in g["members"]:
            medal = MEDALS.get(m["rank"], "▫️")
            streak = f" 🔥{m['streak']}" if m["streak"] else ""
            cheers = f" · 👏{m['cheers_today']}" if m["cheers_today"] else ""
            lines.append(f"{medal} {esc(m['name'])}{' (you)' if m['you'] else ''}{streak} "
                         f"{GENG_STATUS[m['status']]}{cheers}")
        lines.append(geng_cheer_line(g))
    lines.append("\nKawan cuma nampak streak & on track hari ni, bukan jumlah duit you.")
    return "\n".join(lines)


def geng_kb(circles: list[dict]) -> Kb:
    rows = []
    for g in circles:
        friends = [m for m in g["members"] if not m["you"]]
        # people who need it most first: over today, then everyone else
        friends.sort(key=lambda m: m["under_today"])
        btns = [Btn(f"{'✓' if m['cheered'] else '👏'} {m['name'][:14]}",
                    callback_data=f"gg:cheer:{g['code']}:{m['id']}") for m in friends[:4]]
        rows += [btns[i:i + 2] for i in range(0, len(btns), 2)]
    rows.append([Btn("🔑 Masuk kod", callback_data="gg:join"), Btn("➕ Buat geng", callback_data="gg:new")])
    if circles:
        rows.append([Btn("🚪 Keluar geng", callback_data="gg:leavemenu")])
    return Kb(rows)


async def notify_cheer(bot_, from_name: str, friend, circle_name: str, app: Application | None = None) -> None:
    """Tell the friend someone cheered them. Demo friends (negative ids) have no chat."""
    if friend is None or friend["tg_id"] <= 0:
        return
    try:
        await bot_.send_message(
            friend["chat_id"],
            f"👏 <b>{esc(from_name or 'Kawan')}</b> cheer you dalam geng <b>{esc(circle_name)}</b>!\n"
            "Geng you sokong you. Jom jaga bajet hari ni 💪", parse_mode=HTML)
    except Forbidden:
        pause_user(app, friend["tg_id"])
    except Exception:  # friend blocked the bot, etc.
        log.exception("Could not send cheer to %s", friend["tg_id"])


async def show_geng(message, tg_id: int, edit: bool = False) -> None:
    with db.connect() as c:
        circles = service.geng_view(c, tg_id)
    text, kb = geng_text(circles), geng_kb(circles)
    if edit:
        await message.edit_text(text, parse_mode=HTML, reply_markup=kb)
    else:
        await message.reply_text(text, parse_mode=HTML, reply_markup=kb)


async def geng_join_reply(message, tg_id: int, code: str) -> None:
    with db.connect() as c:
        status, name = service.geng_join_code(c, tg_id, code)
    if status == "ok":
        await message.reply_text(f"🎉 Dah join geng <b>{esc(name)}</b>!", parse_mode=HTML)
        await show_geng(message, tg_id)
    else:
        await message.reply_text(GENG_JOIN_MSG[status].format(name=esc(name or "")), parse_mode=HTML)


async def cmd_geng(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        if db.get_user(c, tg_id) is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
    context.user_data.pop("await", None)
    if context.args:  # /geng K7M2QX
        await geng_join_reply(update.effective_message, tg_id, "".join(context.args))
        return
    await show_geng(update.effective_message, tg_id)


async def on_geng(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q.data.startswith("gg:cheer:"):  # a cheer answers with its own message
        await q.answer()
    tg_id = q.from_user.id
    action = q.data.split(":", 2)[1:]
    if action[0] == "join":
        context.user_data["await"] = {"kind": "geng_code"}
        await ask(q.message, "🔑 Taip kod geng yang kawan bagi (6 huruf).", "cth: K7M2QX")
    elif action[0] == "new":
        context.user_data["await"] = {"kind": "geng_name"}
        await ask(q.message, "➕ Nak namakan geng apa?", "cth: Geng Kolej")
    elif action[0] == "leavemenu":
        with db.connect() as c:
            circles = db.gengs_of(c, tg_id)
        rows = [[Btn(f"🚪 {g['name']}", callback_data=f"gg:leave:{g['code']}")] for g in circles]
        rows.append([Btn("↩️ Balik", callback_data="gg:back")])
        await q.edit_message_text("Nak keluar geng mana?", reply_markup=Kb(rows))
    elif action[0] == "cheer" and len(action) > 1:
        code, _, to = action[1].partition(":")
        with db.connect() as c:
            status, friend = service.geng_cheer(c, tg_id, code, to)
            me = db.get_user(c, tg_id)
            name = next((g["name"] for g in db.gengs_of(c, tg_id) if g["code"] == code), "")
        if status == "ok":
            await notify_cheer(context.bot, me["name"] if me else "", friend, name, context.application)
            await q.answer(f"👏 Cheer dihantar ke {friend['name'] or 'kawan'}!")
        else:
            await q.answer({"already": "Dah cheer dia hari ni 👍", "self": "Tak boleh cheer diri sendiri 😄"}
                           .get(status, "Geng ni dah tiada."))
        if status == "ok":
            await show_geng(q.message, tg_id, edit=True)
    elif action[0] == "leave" and len(action) > 1:
        with db.connect() as c:
            service.geng_leave_code(c, tg_id, action[1])
        await show_geng(q.message, tg_id, edit=True)
    else:
        await show_geng(q.message, tg_id, edit=True)


async def geng_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE, name: str) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        status, code = service.geng_create_named(c, tg_id, name)
    if status == "full":
        await update.message.reply_text(GENG_JOIN_MSG["full"])
        return
    await update.message.reply_text(
        f"🎉 {'' if name.strip().lower().startswith('geng') else 'Geng '}<b>{esc(name.strip()[:30])}</b> siap!\n\nKongsi kod ni dengan kawan: <code>{code}</code>\n"
        f"Dorang taip <code>/geng {code}</code> dalam bot, atau masuk kod kat website.", parse_mode=HTML)


# Demo mode (for judges) --------------------------------------------------------------------

def demo_menu() -> Kb:
    rows = [
        [Btn("🍛 Check-in waktu makan", callback_data="dm:chk")],
        [Btn("🌙 Ringkasan malam", callback_data="dm:rc")],
        [Btn("📅 Semakan hari gaji", callback_data="dm:rv")],
        [Btn("👥 Geng Jimat", callback_data="dm:gg")],
    ]
    if config.WEB_URL:
        rows.append([Btn("📊 Buka dashboard", web_app=WebAppInfo(url=config.WEB_URL))])
    return Kb(rows)


DEMO_TEXT = (
    "🧪 <b>Mod demo siap!</b>\n\n"
    "Saya dah isi 7 minggu belanja contoh, tabung, streak, semakan hari gaji dan satu Geng demo, "
    "supaya you boleh tengok semua feature sekarang.\n\n"
    "Biasanya mesej-mesej ni datang sendiri ikut masa (waktu makan, 10 malam, hari gaji). "
    "Tekan butang untuk cuba terus 👇\n\n"
    "Nak tambah belanja? Tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah.\n"
    "Habis cuba? /padam untuk buang data demo, kemudian /start untuk plan sendiri."
)


async def run_demo(message, context: ContextTypes.DEFAULT_TYPE, tg) -> None:
    with db.connect() as c:
        service.seed_demo(c, tg.id, message.chat_id, tg.first_name or "")
        user = db.get_user(c, tg.id)
    context.user_data.clear()
    schedule_user(context.application, user)
    await message.reply_text("👇 Butang belanja dah ada kat bawah.", reply_markup=LOG_KB)  # puts the buttons under the box
    text = DEMO_TEXT
    if config.WEB_URL:
        text += ("\n\n📊 <b>Jangan lupa dashboard!</b> Tekan Buka dashboard kat bawah untuk tengok graf, "
                 "sejarah 7 minggu & tabung contoh dalam satu skrin.")
    await message.reply_text(text, parse_mode=HTML, reply_markup=demo_menu())


async def cmd_demo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
    if user is not None and not user["is_demo"]:
        kb = Kb([[Btn("Ya, guna data contoh", callback_data="dm:go"), Btn("Tak jadi", callback_data="dm:no")]])
        await update.effective_message.reply_text(
            "Mod demo akan <b>ganti</b> data you dengan data contoh. Teruskan?\n\n"
            f"Data sebenar you disimpan {db.TRASH_DAYS} hari: habis cuba, taip /padam kemudian /start "
            "untuk pulihkan.", parse_mode=HTML, reply_markup=kb)
        return
    await run_demo(update.effective_message, context, update.effective_user)


async def demo_from_onboarding(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await run_demo(update.message, context, update.effective_user)
    return ConversationHandler.END


async def on_demo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    action = q.data.split(":")[1]
    tg_id = q.from_user.id
    if action == "no":
        await q.answer()
        await q.edit_message_text("Okay, data kekal 👍")
        return
    if action == "go":
        await q.answer()
        await q.edit_message_reply_markup(None)
        await run_demo(q.message, context, q.from_user)
        return
    with db.connect() as c:
        user = db.get_user(c, tg_id)
    if user is None or not user["is_demo"]:
        await q.answer("Taip /demo dulu")
        return
    await q.answer()
    if action == "chk":
        await send_checkin(context.bot, tg_id, "lunch", force=True)
    elif action == "rc":
        await send_recap(context.bot, tg_id)
    elif action == "rv":
        with db.connect() as c:
            review = service.ensure_review(c, user)
        if review is None or service.review_needs(review) is None:
            await q.message.reply_text("Semakan hari gaji dah dijawab 👍 Taip /demo untuk mula semula.")
            return
        text, kb = review_prompt(review)
        await q.message.reply_text(text, parse_mode=HTML, reply_markup=kb)
    elif action == "gg":
        await show_geng(q.message, tg_id)


# Tabung withdrawal (overspend rescue) ------------------------------------------------------------

async def on_tabung_withdraw(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    amount = float(q.data.split(":")[1])
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        moved = service.withdraw_tabung(c, tg_id, amount)
        db.log_event(c, tg_id, "tabung_withdraw", amount=moved)
        snap = service.snapshot(c, user)
    await q.edit_message_reply_markup(None)
    await q.message.reply_text(
        f"💰 {rm(moved)} dari tabung masuk bajet makan.\n"
        f"Bajet esok: <b>{rm(snap.tomorrow_budget)}/hari</b>\n💰 Tabung Goal: {rm(snap.tabung)}",
        parse_mode=HTML)


# Meal check-ins (Tanya) -------------------------------------------------------------------------

async def checkin_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_id, at = context.job.data
    await send_checkin(context.bot, tg_id, at, app=context.application)


def meal_word(at: str) -> str:
    h, m = (int(x) for x in at.split(":"))
    minutes = h * 60 + m
    if minutes < 10 * 60 + 30:
        return "pagi"
    if minutes < 15 * 60:
        return "tengah hari"
    if minutes < 18 * 60 + 30:
        return "petang"
    return "malam"


async def send_checkin(bot, tg_id: int, at: str, force: bool = False, app: Application | None = None) -> None:
    """Ask "Dah makan?" for the reminder at `at` ("HH:MM"; "lunch"/"dinner" also accepted)."""
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None:
            return
        rows = db.txns_on(c, tg_id, db.today())
        if at in ("lunch", "dinner"):
            at = user["lunch_time"] if at == "lunch" else user["dinner_time"]
        since_hour = max(0, int(at.split(":")[0]) - 3)  # a meal logged in the last ~3 hours
        recent = [r for r in rows if r["category"] == MAKAN
                  and datetime.fromisoformat(r["ts"]).hour >= since_hour]
        amounts = habit_amounts(c, tg_id)
        db.log_event(c, tg_id, "checkin_sent", at=at, recent=len(recent))
    label = db.reminder_labels(user).get(at)
    name = label or f"Reminder {meal_word(at)}"
    if recent and not force:
        # The user set this reminder, so it always arrives; it just doesn't ask twice for one meal.
        last = recent[-1]
        question = (f"🍛 {esc(name)}: tadi dah rekod makan {rm(last['amount'])} pukul "
                    f"{datetime.fromisoformat(last['ts']).strftime('%H:%M')} 👍\nAda makan lagi lepas tu?")
    else:
        question = f"🍛 {esc(label)}: dah makan? Berapa?" if label else f"🍛 Dah makan {meal_word(at)}? Berapa?"
    kb = Kb([
        [Btn(money_label(a), callback_data=f"chk:{num(a)}") for a in amounts],
        [Btn("Tak, itu je 👍" if recent and not force else "Belum / tak makan", callback_data="chk:skip"),
         Btn("Lain jumlah", callback_data="chk:other")],
    ])
    try:
        await bot.send_message(user["chat_id"], question, parse_mode=HTML, reply_markup=kb)
    except Forbidden:
        pause_user(app, tg_id)


async def on_checkin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    choice = q.data.split(":")[1]
    tg_id = update.effective_user.id
    await q.edit_message_reply_markup(None)
    with db.connect() as c:
        db.log_event(c, tg_id, "checkin_answer", choice=choice)
    if choice == "skip":
        await q.message.reply_text("Okay 👍 Kalau makan nanti, taip je jumlah (cth: 8).")
        return
    if choice == "other":
        context.user_data["await"] = {"kind": "checkin", "source": "checkin", "category": MAKAN}
        await ask(q.message, "🍛 Berapa ringgit?", "cth: 9.50")
        return
    await record_and_reply(update, context, float(choice), MAKAN, "", "checkin")


# Nightly recap (Tangkap) ------------------------------------------------------------------------

async def recap_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_recap(context.bot, context.job.data, app=context.application)


async def send_recap(bot, tg_id: int, app: Application | None = None) -> None:
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None:
            return
        rows = db.txns_on(c, tg_id, db.today())
        snap = service.snapshot(c, user)
        db.log_event(c, tg_id, "recap_sent")
    body = txn_list(rows) if rows else "Belum ada belanja direkod hari ni."
    status = (f"Makan {rm(snap.spent_today)} / {rm(snap.today_budget)} ✅"
              f"\n💰 +{rm(snap.baki_today)} akan masuk tabung malam ni" if snap.baki_today >= 0 else
              f"Makan {rm(snap.spent_today)} / {rm(snap.today_budget)}: terlebih {rm(snap.over_today)}")
    kb = Kb([
        [Btn("✅ Semua betul", callback_data="rc:ok")],
        [Btn("➕ Ada belanja lupa", callback_data="rc:forgot"), Btn("💰 Ada duit masuk", callback_data="rc:income")],
    ])
    try:
        await bot.send_message(
            user["chat_id"],
            f"📊 <b>Ringkasan hari ni</b>\n{body}\n\n{status}\n\nAda yang tertinggal?",
            parse_mode=HTML, reply_markup=kb)
    except Forbidden:
        pause_user(app, tg_id)


async def on_recap(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    choice = q.data.split(":")[1]
    tg_id = update.effective_user.id
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        db.log_event(c, tg_id, "recap_answer", choice=choice)
        snap = service.snapshot(c, user)
        streak = service.current_streak(c, tg_id) + (1 if snap.baki_today >= 0 else 0)
        amounts = habit_amounts(c, tg_id)
    if choice == "ok":
        await q.edit_message_reply_markup(None)
        msg = f"Mantap! 🔥 Streak {streak} hari. Jumpa esok 👋" if streak else "Okay, noted! Esok cuba lagi 💪 Jumpa esok 👋"
        await q.message.reply_text(msg)
    elif choice == "forgot":
        kb = Kb([
            [Btn(f"🍛 {money_label(a)}", callback_data=f"fg:{num(a)}:{MAKAN}") for a in amounts],
            [Btn("⛽ Minyak", callback_data="fg:other:minyak"), Btn("Taip sendiri", callback_data="fg:other:")],
        ])
        await q.message.reply_text("Apa yang lupa?", reply_markup=kb)
    elif choice == "income":
        await ask_income_kind(q.message)


async def on_forgot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    _, amount, cat = q.data.split(":")
    if amount == "other":
        context.user_data["await"] = {"kind": "forgot", "source": "recap", "category": cat or None}
        if cat == MINYAK:
            await ask(q.message, "⛽ Berapa ringgit minyak?", "cth: 20")
        else:
            await q.message.reply_text("Apa yang lupa?", reply_markup=Kb(
                [[Btn(CATEGORY_LABEL[c], callback_data=f"tx:cat:{c}") for c in CATEGORIES]]))
        return
    await q.edit_message_reply_markup(None)
    await record_and_reply(update, context, float(amount), cat, "", "recap")
    kb = Kb([[Btn("Tak, dah semua ✅", callback_data="rc:ok"), Btn("Ada lagi", callback_data="rc:forgot")]])
    await q.message.reply_text("Ada lagi?", reply_markup=kb)


# Extra money ------------------------------------------------------------------------------------

INCOME_KINDS = {
    "elaun": "Elaun / gaji",
    "hadiah": "Hadiah / duit raya",
    "balik": "Hutang dibayar balik",
    "pinjam": "Pinjam",
}


async def ask_income_kind(message) -> None:
    kb = Kb([[Btn(v, callback_data=f"inc:{k}")] for k, v in INCOME_KINDS.items()])
    await message.reply_text("💰 Duit apa yang masuk?", reply_markup=kb)


async def cmd_duitmasuk(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    with db.connect() as c:
        if db.get_user(c, update.effective_user.id) is None:
            await update.effective_message.reply_text("Taip /start dulu untuk set plan 🙂")
            return
    await ask_income_kind(update.effective_message)


async def on_income_kind(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    kind = q.data.split(":")[1]
    await q.edit_message_reply_markup(None)
    context.user_data["await"] = {"kind": "income_amount", "income_kind": kind}
    await ask(q.message, f"{INCOME_KINDS[kind]}: berapa ringgit?", "cth: 200")


async def income_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE,
                                 kind: str, amount: float) -> None:
    tg_id = update.effective_user.id
    if kind in ("balik", "pinjam"):
        with db.connect() as c:
            db.add_income(c, tg_id, amount, kind, 0, 0)
            db.log_event(c, tg_id, "income", kind=kind, amount=amount)
        note = ("Noted 👍 Ni bukan duit baru, cuma kawan bayar balik. Bajet tak berubah."
                if kind == "balik" else
                "Dicatat sebagai hutang 📝 Bajet tak berubah. Jangan lupa bayar balik ya!")
        await update.effective_message.reply_text(f"{rm(amount)}: {note}")
        return
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        snap = service.snapshot(c, user)
    context.user_data["income"] = {"kind": kind, "amount": amount, "before": snap.today_budget,
                                   "gap": round(snap.behind_plan, 2)}
    half = rm(amount / 2)
    rows = []
    if snap.behind_plan >= 1:
        rows.append([Btn(f"Tutup lubang {rm(min(amount, snap.behind_plan))} dulu, baki bagi dua",
                         callback_data="al:gap")])
    rows += [
        [Btn(f"Bagi dua: {half} tabung + {half} makan", callback_data="al:split")],
        [Btn("Semua tabung", callback_data="al:tabung"), Btn("Semua makan", callback_data="al:makan")],
    ]
    gap_note = (f"\nYou terlebih {rm(snap.behind_plan)} dari plan bulan ni, jadi cadangan saya tutup itu dulu."
                if snap.behind_plan >= 1 else "")
    await update.effective_message.reply_text(
        f"🎉 {rm(amount)} masuk! Nak guna macam mana?{gap_note}", reply_markup=Kb(rows))


async def on_allocate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    info = context.user_data.pop("income", None)
    await q.edit_message_reply_markup(None)
    if info is None:
        await q.message.reply_text("Maaf, sesi ni dah tamat. Taip /duitmasuk semula.")
        return
    mode = q.data.split(":")[1]
    to_makan, to_tabung = budget.allocate_income(info["amount"], mode, info["gap"])
    tg_id = update.effective_user.id
    with db.connect() as c:
        db.add_income(c, tg_id, info["amount"], info["kind"], to_makan, to_tabung)
        db.log_event(c, tg_id, "income", kind=info["kind"], amount=info["amount"], mode=mode,
                     to_makan=to_makan, to_tabung=to_tabung)
        user = db.get_user(c, tg_id)
        snap = service.snapshot(c, user)
    await q.message.reply_text(
        f"✅ {rm(to_makan)} ke bajet makan, {rm(to_tabung)} ke tabung.\n"
        f"Bajet makan hari ni: <b>{rm(snap.today_budget)}</b> (sebelum ni {rm(info['before'])})\n"
        f"💰 Tabung Goal: <b>{rm(snap.tabung)}</b>", parse_mode=HTML)


# Button safety -----------------------------------------------------------------------------------
# Buttons stay in the chat forever: after /padam, after an update to the bot, or from a plan that
# was started over. Every tap is checked here first, so a handler only ever sees data it made.

# An amount above zero: "5", "6.5", "0.50". Zero never matches, so no separate check is needed.
_AMT = r"(?:[1-9]\d{0,6}(?:\.\d{1,2})?|0\.(?:[1-9]\d?|0[1-9]))"
_CAT = "(?:makan|minyak|lain)"


def _button_patterns() -> dict[str, re.Pattern]:
    alts = lambda keys: "(?:" + "|".join(map(re.escape, keys)) + ")"
    raw = {
        "cat": rf"cat:\d+:{_CAT}",
        "tx": rf"tx:(?:add|cancel|cat:{_CAT}|type:{_CAT}|amt:{_CAT}:{_AMT}|undo:\d+)",
        "chk": rf"chk:(?:skip|other|{_AMT})",
        "rc": r"rc:(?:ok|forgot|income)",
        "fg": rf"fg:(?:other|{_AMT}):{_CAT}?",
        "inc": rf"inc:{alts(INCOME_KINDS)}",
        "al": r"al:(?:gap|split|tabung|makan)",
        "tb": rf"tb:{_AMT}",
        "del": r"del:(?:yes|no|restore)",
        "rv": rf"rv:\d+:(?:r:{alts(service.REASONS)}|c:[01])",
        "gg": r"gg:(?:join|new|leavemenu|back|leave:[A-Z0-9]{6}|cheer:[A-Z0-9]{6}:[0-9a-f]{10})",
        "dm": r"dm:(?:go|no|chk|rc|rv|gg)",
        "mn": r"mn:(?:baki|hari|undo|tabung|duitmasuk|plan|geng|demo|padam|menu|akaun)",
        "st": r"st:(?:demo|real)",
        "aim": rf"aim:{_AMT}",
        "fix": r"fix:(?:food|redo)",
        "cm": rf"cm:(?:done|total|{alts(COMMITMENTS)})",
    }
    return {k: re.compile(v) for k, v in raw.items()}


BUTTONS: dict[str, re.Pattern] = {}
NO_PLAN_NEEDED = {"st", "aim", "fix", "cm", "dm", "del", "mn"}  # these work (or explain) without a plan


def valid_button(data: str) -> bool:
    if not BUTTONS:
        BUTTONS.update(_button_patterns())
    pattern = BUTTONS.get(data.split(":", 1)[0])
    return pattern is not None and pattern.fullmatch(data) is not None


async def guard_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    data = q.data or ""
    if not valid_button(data):
        await q.answer("Butang ni dah tak aktif. Tekan ☰ Menu 🙂")
        raise ApplicationHandlerStop
    if data.split(":", 1)[0] not in NO_PLAN_NEEDED:
        with db.connect() as c:
            registered = db.get_user(c, q.from_user.id) is not None
        if not registered:
            await q.answer("Taip /start dulu untuk set plan 🙂", show_alert=True)
            raise ApplicationHandlerStop


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Never leave the user without an answer, and keep the details in the log."""
    log.error("Error while handling an update", exc_info=context.error)
    if not isinstance(update, Update):
        return
    try:
        if update.callback_query:
            await update.callback_query.answer("Maaf, ada masalah 🙏 Cuba lagi.")
    except Exception:
        pass  # already answered
    try:
        if update.effective_message:
            await update.effective_message.reply_text(
                "Maaf, ada masalah kecil 🙏 Cuba lagi, atau tekan ☰ Menu.", reply_markup=LOG_KB)
    except Exception:
        log.exception("Could not tell the user about the error")


# Users who blocked the bot ------------------------------------------------------------------------
# Their data stays. Reminders stop, so the bot doesn't fail at every reminder. Anything they do
# with BakiBot again (unblock, a message, a button, the dashboard) turns the reminders back on.

def pause_user(app: Application | None, tg_id: int) -> None:
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None or user["paused"]:
            return
        db.save_user(c, tg_id, paused=1)
        db.log_event(c, tg_id, "paused")
    if app is not None:
        unschedule_user(app, tg_id)
    log.info("User %s blocked the bot; reminders paused", tg_id)


def resume_user(app: Application | None, tg_id: int) -> bool:
    with db.connect() as c:
        user = db.get_user(c, tg_id)
        if user is None or not user["paused"]:
            return False
        db.save_user(c, tg_id, paused=0)
        db.log_event(c, tg_id, "resumed")
        user = db.get_user(c, tg_id)
    if app is not None:
        schedule_user(app, user)
    log.info("User %s is back; reminders on", tg_id)
    return True


async def resume_on_activity(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs before every handler. Never stops the update."""
    if update.effective_user is not None and update.my_chat_member is None:
        resume_user(context.application, update.effective_user.id)
        with db.connect() as c:
            db.touch(c, update.effective_user.id)  # keeps their dashboard link alive


async def on_block_change(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Telegram tells the bot when a user blocks or unblocks it."""
    change = update.my_chat_member
    if change.chat.type != "private":
        return
    if change.new_chat_member.status in (ChatMemberStatus.BANNED, ChatMemberStatus.LEFT):
        pause_user(context.application, change.from_user.id)
    else:
        resume_user(context.application, change.from_user.id)


# Scheduling -----------------------------------------------------------------------------------

def _parse_time(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m), tzinfo=config.TZ)


def unschedule_user(app: Application, tg_id: int) -> None:
    if app.job_queue is None:
        return
    for job in app.job_queue.jobs():
        if job.name and job.name.startswith(f"{tg_id}:"):
            job.schedule_removal()


def schedule_user(app: Application, user) -> None:
    if app.job_queue is None:
        log.warning("JobQueue not available; install python-telegram-bot[job-queue]")
        return
    tg_id = user["tg_id"]
    unschedule_user(app, tg_id)
    jq = app.job_queue
    for at in db.meal_reminders(user):
        jq.run_daily(checkin_job, _parse_time(at), data=(tg_id, at), name=f"{tg_id}:chk:{at}")
    jq.run_daily(recap_job, _parse_time(user["recap_time"]), data=tg_id, name=f"{tg_id}:recap")


# Monthly review on payday --------------------------------------------------------------------

def review_text(review) -> str:
    start, end = (datetime.fromisoformat(review[k]).date() for k in ("cycle_start", "cycle_end"))
    lines = [f"📅 <b>Bulan lepas dah tamat</b> ({fmt_day(start)} – {fmt_day(end)})",
             f"💰 Tabung Goal: <b>{rm(review['tabung'])}</b>"]
    target = review["goal_target"]
    name = esc(review["goal_name"]) or "Goal"
    if review["achieved"] == 1:
        lines.append(f"🎉 Goal <b>{name}</b> tercapai! ({rm(review['tabung'])} / {rm(target)})")
    elif review["achieved"] == 0:
        pct = round(100 * review["tabung"] / target) if target else 0
        lines.append(f"🎯 Goal <b>{name}</b>: {rm(review['tabung'])} / {rm(target)} ({pct}%), belum capai")
    return "\n".join(lines)


def review_prompt(review, short: bool = False) -> tuple[str, Kb | None]:
    """The review message and its buttons. `short` drops the summary (for follow-up steps)."""
    need = service.review_needs(review)
    text = "" if short else review_text(review)
    rid = review["id"]
    if need == "reason":
        keys = list(service.REASONS)
        rows = [[Btn(service.REASONS[k][0], callback_data=f"rv:{rid}:r:{k}") for k in keys[i:i + 2]]
                for i in range(0, len(keys), 2)]
        return (text + "\n\nKenapa tak capai bulan ni? Pilih satu. Takpe, ini untuk bantu you plan "
                "bulan depan 🙏", Kb(rows))
    if need == "carry":
        if review["achieved"] == 1:
            rows = [[Btn("💰 Simpan terus, bawa ke depan", callback_data=f"rv:{rid}:c:1")],
                    [Btn("🛍 Dah guna untuk goal (RM0)", callback_data=f"rv:{rid}:c:0")]]
            ask = "\n\nTabung ni nak buat apa?"
        else:
            rows = [[Btn("✅ Bawa ke bulan depan", callback_data=f"rv:{rid}:c:1")],
                    [Btn("🔄 Mula semula (RM0)", callback_data=f"rv:{rid}:c:0")]]
            ask = f"\n\nNak bawa tabung {rm(review['tabung'])} ke bulan depan?"
        return (text + ask).strip(), Kb(rows)
    return text, None


async def send_review_step(message, review) -> None:
    need = service.review_needs(review)
    if need is None:
        if review["carry"]:
            msg = "✅ Tabung dibawa ke bulan depan. Jom capai goal bulan ni 💪"
        else:
            msg = "🔄 Tabung dikosongkan. Mula fresh bulan ni!"
        await message.reply_text(
            msg + "\n\n💰 Duit baru masuk? Tekan ☰ Menu → 📝 Ubah plan, supaya bajet bulan ni "
            "ikut duit yang you ada sekarang.\nNak ubah goal? Buka /web → Tabung.")
        return
    if need == "carry" and review["reason"]:
        note = f" ({esc(review['note'])})" if review["note"] else ""
        await message.reply_text(f"Noted: {service.REASONS[review['reason']][0]}{note} 👍", parse_mode=HTML)
    text, kb = review_prompt(review, short=need == "carry" and bool(review["reason"]))
    await message.reply_text(text, parse_mode=HTML, reply_markup=kb)


async def on_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    _, rid, kind, value = q.data.split(":")
    tg_id = update.effective_user.id
    with db.connect() as c:
        review = db.get_review(c, tg_id, int(rid))
        if review is None or service.review_needs(review) is None:
            await q.answer("Dah dijawab 👍")
            await q.edit_message_reply_markup(None)
            return
        await q.answer()
        await q.edit_message_reply_markup(None)
        if kind == "r" and value == "lain":
            context.user_data["await"] = {"kind": "review_note", "review_id": review["id"]}
            await ask(q.message, "Ceritakan sikit kenapa. Satu ayat pun okay ✍️", "cth: banyak program kelab bulan ni")
            return
        if kind == "r":
            review = service.answer_review(c, tg_id, review, reason=value)
        else:
            review = service.answer_review(c, tg_id, review, carry=value == "1")
    await send_review_step(q.message, review)


async def review_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Every morning: on payday, send last month's review to users who haven't seen it."""
    with db.connect() as c:
        users = db.all_users(c)
    for user in users:
        if user["paused"]:
            continue  # sent the morning after they come back
        with db.connect() as c:
            review = service.ensure_review(c, user)
            if review is None or review["sent"] or service.review_needs(review) is None:
                continue
            db.update_review(c, review["id"], sent=1)
        text, kb = review_prompt(review)
        try:
            await context.bot.send_message(user["chat_id"], text, parse_mode=HTML, reply_markup=kb)
        except Forbidden:
            with db.connect() as c:
                db.update_review(c, review["id"], sent=0)
            pause_user(context.application, user["tg_id"])
        except Exception:
            log.exception("Could not send review to %s", user["tg_id"])


async def post_init(app: Application) -> None:
    with db.connect() as c:
        users = db.all_users(c)
    for user in users:
        if not user["paused"]:
            schedule_user(app, user)
    if config.PORT:
        from .web import start_web
        app.bot_data["web_runner"] = await start_web(app)
    if config.WEB_URL:
        await app.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Dashboard", web_app=WebAppInfo(url=config.WEB_URL)))
    await app.bot.set_my_commands([
        ("baki", "Baki makan & minyak hari ni"),
        ("hari", "Senarai belanja hari ni"),
        ("undo", "Padam rekod terakhir"),
        ("tabung", "Simpanan you"),
        ("duitmasuk", "Ada duit masuk"),
        ("plan", "Ubah plan bulanan"),
        ("geng", "Geng Jimat: join kod / buat geng"),
        ("web", "Dashboard"),
        ("demo", "Cuba dengan data contoh"),
        ("padam", "Padam semua data"),
        ("menu", "Semua feature (butang)"),
        ("help", "Bantuan"),
    ])
    if app.job_queue is not None:
        app.job_queue.run_daily(review_job, time(9, 0, tzinfo=config.TZ), name="review")
        app.job_queue.run_once(review_job, 30, name="review-startup")  # catch up after a restart
        app.job_queue.run_daily(purge_trash_job, time(3, 0, tzinfo=config.TZ), name="purge-trash")
    log.info("BakiBot ready, %d users scheduled", len(users))


async def post_shutdown(app: Application) -> None:
    runner = app.bot_data.get("web_runner")
    if runner is not None:
        await runner.cleanup()


def build_app(token: str) -> Application:
    db.init()
    # Half-answered questions (the plan, "taip jumlah") survive a restart or a redeploy.
    state_file = os.path.join(os.path.dirname(os.path.abspath(config.DB_PATH)), "bakibot_state.pickle")
    persistence = PicklePersistence(
        state_file, update_interval=10,
        store_data=PersistenceInput(bot_data=False, chat_data=False, user_data=True, callback_data=False))
    app = (Application.builder().token(token).persistence(persistence)
           .post_init(post_init).post_shutdown(post_shutdown).build())
    number = filters.TEXT & ~filters.COMMAND
    onboarding = ConversationHandler(
        entry_points=[CommandHandler("start", start), CommandHandler("plan", start),
                      CallbackQueryHandler(start, pattern=r"^mn:plan$"),
                      CallbackQueryHandler(got_mode, pattern=r"^st:")],  # the /start buttons always work
        name="onboarding", persistent=True,
        states={
            ASK_MODE: [CallbackQueryHandler(got_mode, pattern=r"^st:"), MessageHandler(number, mode_typed),
                       CallbackQueryHandler(restore_data, pattern=r"^del:restore$")],
            ASK_INCOME: [MessageHandler(number, got_income)],
            ASK_PAYDAY: [MessageHandler(number, got_payday)],
            ASK_COMMIT: [MessageHandler(number, got_commit),
                         CallbackQueryHandler(got_commit_button, pattern=r"^cm:")],
            ASK_SAVE: [MessageHandler(number, got_save)],
            ASK_FUEL: [MessageHandler(number, got_fuel)],
            ASK_AIM: [MessageHandler(number, got_aim_text),
                      CallbackQueryHandler(got_aim_button, pattern=r"^aim:"),
                      CallbackQueryHandler(got_fix, pattern=r"^fix:")],
        },
        fallbacks=[CommandHandler("batal", cancel), CommandHandler("demo", demo_from_onboarding)],
        allow_reentry=True,
    )
    app.add_handler(TypeHandler(Update, resume_on_activity), group=-2)
    app.add_handler(ChatMemberHandler(on_block_change, ChatMemberHandler.MY_CHAT_MEMBER), group=-3)
    app.add_handler(CallbackQueryHandler(guard_button), group=-1)
    app.add_error_handler(on_error)
    app.add_handler(onboarding)
    app.add_handler(CommandHandler("batal", cancel_pending))
    app.add_handler(CommandHandler("baki", cmd_baki))
    app.add_handler(CommandHandler("hari", cmd_hari))
    app.add_handler(CommandHandler("undo", cmd_undo))
    app.add_handler(CommandHandler("tabung", cmd_tabung))
    app.add_handler(CommandHandler("duitmasuk", cmd_duitmasuk))
    app.add_handler(CommandHandler("padam", cmd_padam))
    app.add_handler(CommandHandler("geng", cmd_geng))
    app.add_handler(CommandHandler("demo", cmd_demo))
    app.add_handler(CommandHandler("web", cmd_web))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CallbackQueryHandler(on_menu, pattern=r"^mn:"))
    app.add_handler(CallbackQueryHandler(on_category, pattern=r"^cat:"))
    app.add_handler(CallbackQueryHandler(on_txn_action, pattern=r"^tx:"))
    app.add_handler(CallbackQueryHandler(on_checkin, pattern=r"^chk:"))
    app.add_handler(CallbackQueryHandler(on_recap, pattern=r"^rc:"))
    app.add_handler(CallbackQueryHandler(on_forgot, pattern=r"^fg:"))
    app.add_handler(CallbackQueryHandler(on_income_kind, pattern=r"^inc:"))
    app.add_handler(CallbackQueryHandler(on_allocate, pattern=r"^al:"))
    app.add_handler(CallbackQueryHandler(on_tabung_withdraw, pattern=r"^tb:"))
    app.add_handler(CallbackQueryHandler(on_delete, pattern=r"^del:"))
    app.add_handler(CallbackQueryHandler(on_review, pattern=r"^rv:"))
    app.add_handler(CallbackQueryHandler(on_geng, pattern=r"^gg:"))
    app.add_handler(CallbackQueryHandler(on_demo, pattern=r"^dm:"))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(CallbackQueryHandler(old_plan_button))  # plan buttons after the plan is done
    return app


async def old_plan_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    with db.connect() as c:
        registered = db.get_user(c, update.effective_user.id) is not None
    await update.callback_query.answer(
        "Butang ni dah tamat tempoh. Taip /plan untuk ubah plan 🙂" if registered
        else "Butang ni dah tamat tempoh. Taip /start untuk mula 🙂", show_alert=True)
