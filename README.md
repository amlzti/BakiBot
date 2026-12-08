# BakiBot

### Feel your money again, one QR payment at a time.

**BakiBot is a Telegram bot and companion website that tells Malaysian university students how much they have left for food (*makan*) and fuel (*minyak*) right after they pay, checks in with them so they never have to remember to log, and saves whatever they don't spend.**

> **Users don't update the app. The app checks in with them.**

Built by students, for students, for **ILMUcode: Jom Bina Hackathon 2026**.

[**Try the bot**](https://t.me/BakiBotMY_bot) · [**Demo website (no login)**](https://worker-production-8c0e8b98.up.railway.app/demo)

---

## The problem

Scanning a QR code is fast, but it does not *feel* like spending. With cash you watch the notes leave your wallet. With DuitNow, Touch 'n Go eWallet or MAE, the money just disappears.

For a student living on a fixed study loan or allowance, the pattern is familiar: week 1 feels fine, week 2 gets tight, and by week 3 it's instant noodles until payday, with nothing saved. The biggest leaks are not luxuries. They are daily essentials, food and fuel, paid for several times a day in amounts that never feel big on their own.

Three things make this hard to fix:

1. **QR payments make spending invisible.** Nothing tells you, at the moment you pay, what is left for today.
2. **Existing tools look backward and need effort.** Bank and e-wallet history shows the past, and each wallet only sees its own money. Budget apps need manual entry, so people quit within days.
3. **Saving comes last, and rigid budgets break.** Students save "if there's anything left", and there never is. One birthday dinner breaks a fixed daily limit, and then the whole budget stops making sense.

This is our own problem. One of our team members put it plainly: *"I just scan QR and didn't realise my money was running short, and I couldn't save."* We tried budget apps ourselves and never logged anything. So we made one rule for BakiBot: **the user should not have to remember anything.**

## Our solution: the 3T

| | What it does | Why it works |
|---|---|---|
| **Tanya** (it asks you) | At lunch and dinner the bot messages you first: *"Dah makan? Berapa?"* One tap to answer. | You never have to remember to open an app. |
| **Tangkap** (it catches what you forget) | At 10 PM it shows today's list and asks if anything is missing. | Spotting a gap in a list is far easier than remembering from nothing. |
| **Teman** (friends keep you going) | **Geng Jimat** circles share streaks and a group tabung, never amounts. | Saving becomes a shared habit, with privacy protected. |

On top of that, BakiBot **recalculates your daily budget after every overspend** (so one bad day doesn't ruin the month) and **moves your unspent daily budget into a virtual tabung automatically**, so saving is a side effect of staying under the limit.

## Try it

**Fastest (1 minute):** open [the bot](https://t.me/BakiBotMY_bot), tap **Start**, then type `/demo`. The bot fills in example data so you can see every feature straight away.

**Use it for real:** tap **Start** and answer 5 short questions. After you pay, tap **🍛 Makan**, **⛽ Minyak** or **📦 Lain** and pick the amount. The bot replies with how much you have left for today.

**No Telegram?** Open the [demo website](https://worker-production-8c0e8b98.up.railway.app/demo), no login needed.

## How it works

1. **Pay** with DuitNow, TNG or MAE as usual.
2. **Tap** 🍛 Makan, ⛽ Minyak or 📦 Lain under the chat, then tap the amount.
3. **See your baki**: what's left for food today and fuel this week.
4. **Relax.** The bot checks in at meal times and recaps at night, and unspent budget flows into your tabung.

Example of the daily budget (sample numbers):

```
Money in this month        RM1,200
− Commitments                RM300
− Saving aim                 RM100
− Fuel (RM40 × 4 weeks)      RM160
= Left for food              RM640
÷ 30 days → about RM21 per day
```

Spend RM17 of a RM20 limit and RM3 goes into your tabung. Overspend, and the budget is recalculated: `today's food budget = food money left ÷ days left until payday`. You see the new number straight away, not at the end of the month.

## Features

- **Log in two taps.** Tap **🍛 Makan**, **⛽ Minyak** or **📦 Lain**, then tap the amount. Undo or add more with one tap.
- **Daily budget that adjusts.** Your makan money is split across the days until payday. Spend too much today and tomorrow's budget adapts, without blame.
- **Tabung.** Whatever you don't spend on makan goes into a virtual tabung at the end of the day. Set a goal and watch it fill.
- **Reminders.** Lunch and dinner check-ins, plus a 10 PM recap. Change the times, add more reminders or remove them in the website's **Settings → Reminders**.
- **Payday check-in.** On payday it looks back at last month. If you missed your savings goal, it asks why, then whether to keep the tabung for next month or start fresh.
- **Extra money.** Log allowance, pay or gifts with `/duitmasuk`.
- **Geng Jimat.** Join friends' circles with a code (`/geng KOD`) and cheer each other on. Friends only see streaks, never amounts.
- **Website.** Charts, history, tabung and settings, on phone or laptop. Open it from the **Dashboard** button in the chat or with `/web`. Login is through Telegram, with no password.
- **Malay or English.** Friendly Malaysian student tone, never guilt.

## Why BakiBot is different

| Typical budget app | BakiBot |
|---|---|
| Open the app and type every entry | Two taps, or answer the bot with one tap |
| You must remember to log | The bot asks you, and the nightly recap fills the gaps |
| Charts of the past | What's left *right now*, at the moment you pay |
| Tracks every category | Focuses on the two daily essentials: food and fuel |
| Saving is a separate effort | Unspent budget goes to the tabung automatically |
| Solo, generic, English | Friends' streaks, built for Malaysian students |

## Privacy

Money is personal, so privacy is part of the design:

- BakiBot **never connects to your bank** and **never holds money**. It only knows what you tell it.
- **No account numbers** are stored.
- Geng Jimat groups see **streaks and under/over-limit status only, never amounts**.
- **One command deletes all your data**: `/padam`.

## Impact and SDGs

BakiBot supports **SDG 8** (Decent Work and Economic Growth, through early financial capability), **SDG 4** (Quality Education, learning budgeting by doing), **SDG 12** (Responsible Consumption, making spending visible at the point of purchase) and **SDG 1** (No Poverty, a small savings buffer and a survival floor for food money). It is free and works inside Telegram, so there is no new app to download.

We tested BakiBot with a small group of users. Because of limited time before the deadline, we recorded data and collected feedback over the first 2 days, looking at food spending, days under the daily limit and savings. The testers are continuing to use BakiBot for 3 more days after submission, and we will use their feedback to keep improving it. With a test this short, we treat the results as an early signal, not proof of long-term change.

## Commands

You don't need to type these. Tap **📊 Baki**, **💰 Tabung** or **☰ Menu** under the chat and every feature is a button. Typing still works:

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

## Tech stack

- **Bot:** Python, `python-telegram-bot`
- **Database:** SQLite, shared by the bot and the website
- **Hosting:** Railway, with a persistent volume for the database
- **Login:** Telegram identity with a private `/web` link, no password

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

## Roadmap

- More categories beyond food and fuel, such as transport and printing
- More language and tone options for different student communities
- Financial-literacy partnerships with universities, using anonymous aggregated data only
- Wider rollout to other young people, such as first-jobbers

## Team

Universiti Teknologi PETRONAS, ILMUcode: Jom Bina Hackathon 2026.

- Nur Amalia Izzati binti Mohamad Azni
- Putri Umairul Zahra binti Mohamad Rafi
- 'Aisha Safiyyah binti Shamsul Rahman
- 'Afifah Syakirah binti Ahmad Shamil

---

*BakiBot is a tracking tool, not a bank record. Its baki is only as accurate as what you tell it.*

*BakiBot is a tracking tool, not a bank record. Its baki is only as accurate as what you tell it.*
- `bakibot/web.py`, `bakibot/static/` – website
- `bakibot/budget.py` – budget maths
- `bakibot/parsing.py` – reading what you type
- `bakibot/db.py`, `bakibot/service.py` – database and tabung
- disclaimer: ILMUcode (backend) & claude (design & brainstorming) are being used in creating this bot
