# BakiBot 🐷

A Telegram bot for Malaysian students who pay by QR and lose track of **makan** and **minyak** money.
After paying, type `8`, `makan 12 nasi kandar` or `m 20` and BakiBot replies with what is left for today.

## How to test (for judges)

Replace `YOUR_BOT` and `YOUR_URL` with the live bot username and Railway address.

**Option A: the real thing (2 minutes, needs Telegram)**
1. Open `t.me/YOUR_BOT` and tap **Start**. Answer 5 quick questions (income, payday, commitments, savings, fuel).
2. Type an expense: `makan 12`, `8`, or `m 20` (minyak). BakiBot replies with what's left for today.
3. Tap **Dashboard** (bottom left of the chat) to open the website inside Telegram, or type `/web` for a laptop link.
4. Join our demo circle: type `/geng GENG26`.

**Option B: the demo (1 minute, everything already filled in)**
- In Telegram, type **`/demo`**. BakiBot fills your account with 7 weeks of sample spending, a tabung, a streak, a payday check-in and a Geng. Buttons let you trigger the meal check-in, the 10 PM recap and the payday check-in right away, instead of waiting for those times. Type `/padam` when done, then `/start` to set your own plan.
- No Telegram? Open **`YOUR_URL/demo`**: the full dashboard with sample data, no login. Nothing you do there is saved.

Demo accounts are marked in the database and left out of `scripts/export_stats.py`, so the real-user numbers stay honest.

## What it does

| Feature | How |
|---|---|
| Quick logging | `8` = makan RM8 · `m 20` = minyak · `lain 15 buku` = other. A note like `20 petronas` is filed as minyak. |
| Monthly plan | `/start` asks income, payday, commitments (tap Sewa, Bil phone, Internet, Langganan, Kirim family, Transport, Ansuran, Lain-lain one by one, or type one total), saving aim, fuel per week, then suggests a daily makan budget. The user picks their own aim. |
| Daily baki | Today's budget = makan money left ÷ days until payday, so overspending spreads itself over the rest of the month. |
| Tabung | Unspent makan budget moves to a virtual tabung when the day ends. |
| Overspend rescue | If tomorrow's budget falls below the floor (RM10), offer to use the tabung. |
| Tanya (check-ins) | 1:30 PM and 8 PM: "Dah makan? Berapa?" with one-tap amounts. Skipped if a meal is already logged. |
| Tangkap (nightly recap) | 10 PM: today's list, then *Semua betul / Ada belanja lupa / Ada duit masuk*. |
| Payday check-in | On payday (9 AM) BakiBot reviews the month that ended. Goal missed: asks why (buttons, or type your own), then whether to carry the tabung to next month or start fresh. Goal reached: carry it or mark it used. The same card shows on the website Home. |
| Extra money | Elaun, hadiah, hutang dibayar balik, pinjam. New money can cover the gap first, then split tabung/makan. |
| Demo mode | `/demo` in Telegram and `/demo` on the website (sample data, no login) so anyone can see every feature in a minute. |
| Proof numbers | Every action is stored in `events`; `scripts/export_stats.py` prints the numbers. |

BakiBot never touches bank accounts. It only tracks what the user tells it.

## Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then put your BOT_TOKEN from @BotFather in .env
python -m bakibot
```

Tests:

```bash
pip install pytest && python -m pytest
```

## Deploy on Railway

1. New project → Deploy from GitHub repo → `bakibot`.
2. Add a **Volume** mounted at `/data`.
3. Variables: `BOT_TOKEN`, `DB_PATH=/data/bakibot.db`.
4. Settings → Networking → **Generate Domain**. Copy the `https://...up.railway.app` address and add it as the variable `WEB_URL`.
5. `railway.json` sets the start command (`python -m bakibot`), one replica and auto-restart. Only run **one** copy of the bot per token (Telegram polling).

The bot and the web dashboard run in the same process and share the database. Railway sets `PORT`, which turns the dashboard on.

## Web dashboard

- Inside Telegram: the **Dashboard** menu button (set automatically when `WEB_URL` is set) opens it as a Mini App. Login uses Telegram's signed data, so no password.
- In a browser: `/web` sends a private link that logs in for 30 days.
- Geng Jimat in Telegram: `/geng` lists your circles with buttons to join by code, create, or leave; `/geng K7M2QX` joins directly.
- Pages: Home, Spending (week/month chart, top places), History (change category, delete), Tabung (savings goal), Geng Jimat (join or create up to 10 circles by code; friends see streaks only, never amounts), Settings.
- Run locally: set `PORT=8080` and `WEB_URL=http://localhost:8080` in `.env`, then `python -m bakibot`.

## Proof numbers

```bash
python scripts/export_stats.py /data/bakibot.db
```

## Code map

- `bakibot/budget.py` – pure budget maths (tested)
- `bakibot/parsing.py` – parsing typed logs (tested)
- `bakibot/db.py`, `bakibot/service.py` – SQLite storage, day closing, tabung
- `bakibot/bot.py` – Telegram handlers and scheduled jobs
- `bakibot/web.py`, `bakibot/static/index.html` – web dashboard and its API
