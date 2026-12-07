# BakiBot 

A Telegram bot that helps Malaysian students keep track of their **makan** and **minyak** money.
After you pay, tap **🍛 Makan**, **⛽ Minyak** or **📦 Lain** and pick the amount. BakiBot tells you how much you have left for today.

## Try it

- **Bot:** [t.me/BakiBotMY_bot](https://t.me/BakiBotMY_bot)
- **Demo website, no login:** [worker-production-8c0e8b98.up.railway.app/demo](https://worker-production-8c0e8b98.up.railway.app/demo)

**Fastest (1 minute):** open the bot, tap **Start**, then type `/demo`.
The bot fills in example data, so you can see every feature straight away.

**Use it for real:** tap **Start** and answer 5 short questions.
After you pay, tap **🍛 Makan** (or Minyak / Lain) at the bottom and pick the amount. The bot replies with how much you have left for today.

**No Telegram?** Open the demo website above.

## What it does

- **Log in two taps.** Tap **🍛 Makan**, **⛽ Minyak** or **📦 Lain** under the chat, then tap the amount. Undo or add more with one tap.
- **Daily budget.** Your makan money is split across the days until payday. Spend too much today and tomorrow's budget adjusts.
- **Tabung.** Whatever you don't spend on makan goes into a virtual tabung at the end of the day.
- **Reminders.** At lunch and dinner the bot asks "Dah makan? Berapa?". At 10 PM it shows today's list so you can add anything you forgot. Change the times, add more reminders or remove them in the website's **Settings → Reminders**.
- **Payday check-in.** On payday it looks back at last month. If you missed your savings goal, it asks why, then whether to keep the tabung for next month or start fresh.
- **Geng Jimat.** Join friends' circles with a code (`/geng KOD`) and cheer each other on. Friends only see streaks, never amounts.
- **Website.** Charts, history, tabung and settings, on phone or laptop. Open it from the **Dashboard** button in the chat or with `/web`.

BakiBot never connects to your bank. It only knows what you tell it.

## Commands

You don't need to type these: tap **📊 Baki**, **🐷 Tabung** or **☰ Menu** under the chat and every feature is a button. Typing still works:

| Command | What it does |
|---|---|
| `/start` | Set up your monthly plan |
| `/baki` | How much is left today |
| `/hari` | Today's spending |
| `/undo` | Remove the last entry |
| `/tabung` | Your savings |
| `/duitmasuk` | Add extra money (elaun, hadiah…) |
| `/geng` | Geng Jimat circles |
| `/web` | Open the website |
| `/demo` | Try with example data |
| `/padam` | Delete all your data |
| `/menu` | All features as buttons |

## Run it yourself

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # put your BOT_TOKEN from @BotFather in .env
python -m bakibot
```

Tests: `pip install pytest && python -m pytest`

**Deploy on Railway:** deploy this repo, add a Volume at `/data`, set `BOT_TOKEN` and `DB_PATH=/data/bakibot.db`, generate a domain and set it as `WEB_URL`.

**Usage numbers** (demo accounts are not counted): `python scripts/export_stats.py /data/bakibot.db`

## Code map

- `bakibot/bot.py` – Telegram bot
- `bakibot/web.py`, `bakibot/static/` – website
- `bakibot/budget.py` – budget maths
- `bakibot/parsing.py` – reading what you type
- `bakibot/db.py`, `bakibot/service.py` – database and tabung
