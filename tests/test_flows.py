"""Every Telegram flow, end to end, through the real handlers.

Run `FLOWS_OUT=flows.md python -m pytest tests/test_flows.py` to also write a readable
transcript of each flow.
"""
from __future__ import annotations

import os

from flow_harness import Harness, run

from datetime import timedelta

from bakibot import bot, config, db


def payday_in_15_days() -> str:
    """A payday 15 days away, so the plan maths is the same whatever day the tests run."""
    return str((db.today() + timedelta(days=15)).day)

SECTIONS: list[tuple[str, int]] = []  # (title, index into the log where it starts)


def section(h: Harness, title: str) -> None:
    SECTIONS.append((title, len(h.tg.log)))


async def scenario(h: Harness, h2: Harness) -> None:
    section(h, "0. User baru belum /start")
    r = await h.type("hai")
    assert "/start dulu" in r

    section(h, "1. /start: set plan (dengan nombor salah macam dalam screenshot)")
    r = await h.type("/start")
    assert "Cuba demo dulu" in r and "1/5" not in r
    r = await h.type("1200")
    assert "Pilih satu dulu" in r
    r = await h.tap("Set plan sebenar")
    assert "1/5" in r and "sebenar" in r
    r = await h.type("empat ratus")
    assert "taip nombor" in r
    await h.type("400.70")
    r = await h.type("40")
    assert "1 hingga 31" in r
    r = await h.type(payday_in_15_days())
    assert "3/5" in r and "15 hari" in r
    await h.tap("Transport")
    r = await h.type("109")
    assert "baki RM291.70" in r
    await h.tap("Ansuran")
    r = await h.type("10400")
    assert "❌" in r and "RM291.70" in r
    r = await h.type("100")
    assert "baki RM191.70" in r
    r = await h.tap("Siap")
    assert "4/5" in r
    r = await h.type("20000")
    assert "❌" in r
    r = await h.type("50")
    assert "5/5" in r and "RM141.70" in r
    assert "Kena bawah RM66.12 seminggu" in r  # 141.70 over 15 days
    r = await h.type("70")  # RM70 a week for 15 days = RM150, more than RM141.70
    assert "❌" in r
    r = await h.type("10")  # RM10 a week for 15 days = RM21.43
    assert "Untuk makan: RM120.27" in r and "15 hari sampai duit masuk = cadangan RM8.01/hari" in r
    assert "[RM8.01]  [RM8]  [RM6]" in r  # no button above the suggestion
    r = await h.type("50")
    assert "❌" in r and "maksimum RM8.01" in r
    assert "RM8.01/hari tak cukup untuk makan" in h.tg.log[-3][1] and "Simpanan RM50.00 → RM20.27" in h.tg.log[-3][1]
    r = await h.tap("Guna cadangan")  # food first: saving cut just enough for RM10 a day
    assert "Simpanan: RM20.27" in r and "cadangan RM10.00/hari" in r and "tak cukup" not in r
    r = await h.type("3")
    assert "Plan siap! Makan RM3.00/hari" in r and "dashboard" not in r  # one short message, no wall of text
    assert len(r.splitlines()) <= 6
    assert h.tg.reply_kb == [["🍛 Makan", "⛽ Minyak", "📦 Lain"], ["📊 Baki", "💰 Tabung", "☰ Menu"]]

    section(h, "2. Log belanja dengan butang 🍛 Makan / ⛽ Minyak / 📦 Lain")
    r = await h.type("🍛 Makan")
    assert "berapa?" in r
    r = await h.tap("RM5")
    assert "✅ RM5.00" in r and "terlebih RM2.00" in r
    assert "Tahu tak?" in r and "[📊 Buka dashboard]" in r  # the website, on their first record
    r = await h.tap("Tukar ⛽ Minyak")
    assert "⛽ Minyak" in r
    r = await h.tap("Tambah lagi")
    assert "Nak tambah apa?" in r
    await h.tap("📦 Lain")
    r = await h.tap("Jumlah lain")
    assert "taip jumlah" in r
    r = await h.type("15")
    assert "✅ RM15.00" in r and "📦 Lain" in r
    assert "Tahu tak?" not in r  # only once
    r = await h.tap("Undo")
    assert "dipadam" in r
    r = await h.type("⛽ Minyak")
    await h.tap("RM10")

    section(h, "3. Taip terus tanpa butang")
    r = await h.type("makan 12 nasi lemak")
    assert "✅ RM12.00 · nasi lemak" in r
    r = await h.type("m 20")
    assert "⛽ Minyak" in r
    r = await h.type("abc")
    assert "Tak faham" in r

    section(h, "4. Butang bawah chat: 📊 Baki, 💰 Tabung")
    r = await h.type("📊 Baki")
    assert "Baki makan hari ni" in r or "Makan hari ni" in r
    r = await h.type("💰 Tabung")
    assert "Tabung" in r

    section(h, "5. ☰ Menu: Belanja hari ni, Padam rekod terakhir")
    r = await h.type("☰ Menu")
    assert "Menu" in r
    r = await h.tap("Belanja hari ni")
    assert "nasi lemak" in r
    await h.tap("Padam rekod terakhir")
    r = await h.tap("Tak jadi")
    assert "Okay" in r
    r = await h.tap("Padam rekod terakhir")
    assert "RM20.00" in r
    r = await h.tap("Ya, padam")
    assert "dipadam" in r

    section(h, "6. ☰ Menu: Ada duit masuk")
    await h.tap("Ada duit masuk")
    r = await h.tap("Hadiah")
    assert "berapa ringgit" in r
    r = await h.type("100")
    assert "Nak guna macam mana" in r
    r = await h.tap("Bagi dua")
    assert "RM50.00 ke bajet makan" in r
    await h.type("/duitmasuk")
    await h.tap("Pinjam")
    r = await h.type("30")
    assert "hutang" in r

    section(h, "7. ☰ Menu: Geng Jimat (buat, join, keluar)")
    await h.type("☰ Menu")
    r = await h.tap("Geng Jimat")
    assert "Berjimat lagi senang" in r
    await h.tap("Buat geng")
    r = await h.type("Geng Kolej")
    assert "🎉 Geng Kolej siap" in r
    code = r.split("Kongsi kod ni dengan kawan: ")[1].split()[0]
    r = await h2.type(f"/geng {code}")
    assert "Kawan (you)" in r and "Aina" in r
    r = await h.type("/geng")
    assert "1/2 on track" in r or "2/2 on track" in r
    r = await h.tap("👏 Kawan")
    assert "👏 Cheer dihantar ke Kawan!" in h.tg.toasts
    assert "Aina cheer you dalam geng Geng Kolej" in h2.tg.last_bot()
    assert "👏1" in r
    await h.tap("✓ Kawan")
    assert h.tg.toasts[-1] == "Dah cheer dia hari ni 👍"
    await h2.tap("Masuk kod")
    r = await h2.type("ZZZZZZ")
    assert "tak jumpa" in r
    await h.type("/geng")
    await h.tap("Keluar geng")
    r = await h.tap("🚪 Geng Kolej")
    assert "Berjimat lagi senang" in r

    section(h, "8. ☰ Menu: Ubah plan, lepas tu /batal")
    await h.type("☰ Menu")
    r = await h.tap("Ubah plan")
    assert "Ubah plan bulanan" in r and "ada sekarang" in r
    r = await h.type("/batal")
    assert "Plan lama kekal" in r
    r = await h.type("📊 Baki")
    assert "Baki" in r or "Makan" in r  # old plan still there

    section(h, "9. Peringatan automatik: check-in makan & ringkasan malam")
    r = await h.call(bot.send_checkin(h.app.bot, 1, "lunch", force=True))
    assert "Dah makan" in r
    r = await h.tap("Lain jumlah")
    r = await h.type("6.50")
    assert "RM6.50" in r
    h.note("Reminder seterusnya tetap sampai walaupun dah rekod makan (tak senyap)")
    soon = (db.now() + timedelta(minutes=30)).strftime("%H:%M") if db.now().hour < 23 else "23:30"
    r = await h.call(bot.send_checkin(h.app.bot, 1, soon))
    assert "tadi dah rekod makan RM6.50" in r and "Ada makan lagi" in r, r
    r = await h.tap("Tak, itu je")
    assert "Okay" in r
    r = await h.call(bot.send_recap(h.app.bot, 1))
    assert "Ringkasan hari ni" in r
    await h.tap("Ada belanja lupa")
    await h.tap("🍛 RM")
    r = await h.tap("Tak, dah semua")
    assert "Jumpa esok" in r

    section(h, "10. Command yang ditaip")
    for cmd in ("/baki", "/hari", "/tabung", "/web", "/help", "/menu", "/batal"):
        await h.type(cmd)
    r = await h.type("/undo")
    assert "Dipadam" in r

    section(h, "11. ☰ Menu: Cuba demo")
    await h.type("☰ Menu")
    r = await h.tap("Cuba demo")
    assert "ganti" in r
    r = await h.tap("Ya, guna data contoh")
    assert "Mod demo siap" in r
    r = await h.tap("Check-in waktu makan")
    await h.tap("Belum / tak makan")
    await h.tap("Ringkasan malam")
    await h.tap("Semua betul")
    r = await h.tap("Semakan hari gaji")
    if "Kenapa" in r:
        await h.tap("📚")
    await h.tap("Bawa ke bulan depan")
    await h.tap("👥 Geng Jimat")

    section(h, "12. ☰ Menu: Data & akaun → Padam semua data, lepas tu pulihkan")
    await h.type("☰ Menu")
    assert "Padam semua data" not in h.tg.last_bot()  # not one tap away from the main menu
    await h.tap("Data & akaun")
    r = await h.tap("Padam semua data")
    assert "boleh dipulihkan dalam 7 hari" not in r  # demo data isn't kept
    r = await h.tap("Tak jadi")
    assert "kekal" in r
    await h.type("/padam")
    r = await h.tap("Ya, padam semua")
    assert "dipadam" in r
    r = await h.type("📊 Baki")
    assert "/start dulu" in r
    r = await h.type("/start")
    assert "Cuba demo dulu" in r and "masih boleh dipulihkan" in h.tg.log[-2][1]  # real data from before the demo
    r = await h.tap("Pulihkan data saya")
    assert "dah dipulihkan" in r
    r = await h.type("📊 Baki")
    assert "Tabung" in r and "/start dulu" not in r
    with db.connect() as c:
        assert db.get_user(c, 1)["is_demo"] == 0 and db.get_user(c, 1)["daily_aim"] == 3

    section(h, "13. Tersilap padam data sebenar: pulihkan terus")
    r = await h.type("/padam")
    assert "rekod belanja" in r and "7 hari" in r
    r = await h.tap("Ya, padam semua")
    assert "Tersilap tekan?" in r
    r = await h.tap("Pulihkan data saya")
    assert "dah dipulihkan" in r
    r = await h.type("/padam")
    await h.tap("Ya, padam semua")
    r = await h.type("📊 Baki")
    assert "/start dulu" in r


def write_transcript(h: Harness, path: str) -> None:
    out = ["# BakiBot: flow Telegram (hasil test sebenar)\n"]
    bounds = SECTIONS + [("", len(h.tg.log))]
    for (title, a), (_, b) in zip(bounds, bounds[1:]):
        out.append(f"\n## {title}\n")
        for who, text in h.tg.log[a:b]:
            if who == "user":
                out.append(f"**User:** {text}\n")
            elif who == "toast":
                out.append(f"*(notifikasi kecil: {text})*\n")
            elif who == "error":
                out.append(f"**❗ ERROR:** `{text}`\n")
            else:
                out.append("```\n" + text + "\n```\n")
    open(path, "w").write("\n".join(out))


def test_all_flows(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "flows.db"))
    monkeypatch.setattr(config, "WEB_URL", "https://bakibot.example")
    monkeypatch.setattr(config, "BOT_TOKEN", "123:TEST")
    SECTIONS.clear()

    async def main():
        h = await Harness.create(bot.build_app)
        h2 = Harness(h.app, type(h.tg)(user_id=2, first_name="Kawan"))
        h2.errors = h.errors
        with db.connect() as c:  # the friend already has a plan
            db.save_user(c, 2, chat_id=2, name="Kawan", income=1000, payday_day=1, commitments=0,
                         saving_aim=0, fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30",
                         dinner_time="20:00", recap_time="22:00", first_day=db.today().isoformat(),
                         last_closed=None)
        try:
            await scenario(h, h2)
        finally:
            if os.environ.get("FLOWS_OUT"):
                write_transcript(h, os.environ["FLOWS_OUT"])
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_start_can_go_straight_to_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "demo.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=7, first_name="Baru")
        try:
            await h.type("/start")
            r = await h.tap("Cuba demo dulu")
            assert "Mod demo siap" in r
            r = await h.type("📊 Baki")  # demo data is in, no plan questions asked
            assert "Baki makan" in r or "Makan hari ni" in r
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_stale_and_bad_buttons_always_get_an_answer(tmp_path, monkeypatch):
    """Old buttons after /padam, and button data the bot never made, must not crash or stay silent."""
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "stale.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=8, first_name="Lama")
        try:
            for data in ("chk:5", "rc:ok", "tb:5", "fg:5:makan", "tx:amt:makan:5", "cat:1:minyak"):
                await h.press(data)
                assert h.tg.toasts[-1] == "Taip /start dulu untuk set plan 🙂", data
            for data in ("tx:amt:makan:abc", "chk:nan", "tb:-50", "aim:0", "cat:1:zzz", "inc:zzz", "zz", "rv:1"):
                await h.press(data)
                assert h.tg.toasts[-1].startswith("Butang ni dah tak aktif"), data
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())


def test_old_tabung_button_still_works(tmp_path, monkeypatch):
    """Keyboards sent before the icon change still say the old text: it must still open Tabung."""
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "old.db"))

    async def main():
        h = await Harness.create(bot.build_app, user_id=9, first_name="Lama")
        try:
            with db.connect() as c:
                db.save_user(c, 9, chat_id=9, name="Lama", income=900, payday_day=25, commitments=0,
                             saving_aim=0, fuel_weekly=0, daily_aim=20, floor=10, lunch_time="13:30",
                             dinner_time="20:00", recap_time="22:00", first_day=db.today().isoformat(),
                             last_closed=None)
            r = await h.type("\U0001F437 Tabung")
            assert "Tabung" in r and "Tak faham" not in r
            assert h.tg.reply_kb[1][1] == "💰 Tabung"  # and the keyboard is swapped for the new one
            assert all("\U0001F437" not in t for _, t in h.tg.log if _ == "bot")
        finally:
            await h.close()
        assert not h.errors, h.errors

    run(main())
