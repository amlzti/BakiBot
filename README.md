# BakiBot 

A Telegram bot that helps Malaysian students keep track of their **makan** and **minyak** money.
After you pay, type how much (e.g. `makan 12`) and BakiBot tells you how much you have left for today.

## Try it

- **Bot:** [t.me/BakiBotMY_bot](https://t.me/BakiBotMY_bot)
- **Demo website, no login:** [worker-production-8c0e8b98.up.railway.app/demo](https://worker-production-8c0e8b98.up.railway.app/demo)

**Fastest (1 minute):** open the bot, tap **Start**, then type `/demo`.
The bot fills in example data, so you can see every feature straight away.

**Use it for real:** tap **Start** and answer 5 short questions.
After you pay for something, type it, e.g. `makan 12`. The bot replies with how much you have left for today.

**No Telegram?** Open the demo website above.

## What it does

- **Log in a second.** Type `8` (makan RM8), `m 20` (minyak RM20) or `lain 15 buku` (other).
- **Daily budget.** Your makan money is split across the days until payday. Spend too much today and tomorrow's budget adjusts.
- **Tabung.** Whatever you don't spend on makan goes into a virtual tabung at the end of the day.
- **Reminders.** At lunch and dinner the bot asks "Dah makan? Berapa?". At 10 PM it shows today's list so you can add anything you forgot.
- **Payday check-in.** On payday it looks back at last month. If you missed your savings goal, it asks why, then whether to keep the tabung for next month or start fresh.
- **Geng Jimat.** Join friends' circles with a code (`/geng KOD`) and cheer each other on. Friends only see streaks, never amounts.
- **Website.** Charts, history, tabung and settings, on phone or laptop. Open it from the **Dashboard** button in the chat or with `/web`.

BakiBot never connects to your bank. It only knows what you tell it.

## Commands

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


- `bakibot/budget.py` – pure budget maths (tested)
- `bakibot/parsing.py` – parsing typed logs (tested)
- `bakibot/db.py`, `bakibot/service.py` – SQLite storage, day closing, tabung
- `bakibot/bot.py` – Telegram handlers and scheduled jobs
- `bakibot/web.py`, `bakibot/static/index.html` – web dashboard and its API
