"""Print proof numbers for the hackathon from the bot database.

Usage: python scripts/export_stats.py [path/to/bakibot.db]
"""
import json
import sqlite3
import sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else "bakibot.db"
c = sqlite3.connect(path)
c.row_factory = sqlite3.Row

# Leave out /demo accounts and demo friends: these views hide them from every query below.
cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
demo = "SELECT tg_id FROM main.users WHERE tg_id <= 0" + (" OR is_demo = 1" if "is_demo" in cols else "")
n_demo = c.execute(f"SELECT COUNT(*) n FROM ({demo})").fetchone()["n"]
c.execute(f"CREATE TEMP VIEW users AS SELECT * FROM main.users WHERE tg_id NOT IN ({demo})")
for table in ("txns", "closures", "events", "reviews", "incomes", "tabung"):
    c.execute(f"CREATE TEMP VIEW {table} AS SELECT * FROM main.{table} WHERE tg_id NOT IN ({demo})")

users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
txns = c.execute("SELECT source, COUNT(*) n, SUM(amount) s FROM txns WHERE deleted=0 GROUP BY source").fetchall()
active = c.execute("SELECT COUNT(DISTINCT tg_id) n FROM txns WHERE deleted=0").fetchone()["n"]
days = c.execute("SELECT tg_id, COUNT(DISTINCT day) d FROM txns WHERE deleted=0 GROUP BY tg_id").fetchall()
closures = c.execute("SELECT COUNT(*) n, SUM(spent<=budget) under, SUM(saved) saved FROM closures").fetchone()
events = Counter(r["type"] for r in c.execute("SELECT type FROM events"))
recap_answers = Counter(json.loads(r["data"]).get("choice") for r in
                        c.execute("SELECT data FROM events WHERE type='recap_answer'"))

print(f"Users signed up:            {users}  (not counting {n_demo} demo accounts)")
print(f"Users who logged spending:  {active}")
print(f"Avg days logged per user:   {sum(r['d'] for r in days) / max(1, len(days)):.1f}")
print("Logs by source:")
for r in txns:
    print(f"  {r['source']:<11} {r['n']:>4} logs, RM{r['s'] or 0:,.2f}")
if closures["n"]:
    print(f"Days under budget:          {closures['under']}/{closures['n']} ({100 * closures['under'] / closures['n']:.0f}%)")
    print(f"Moved to tabung:            RM{closures['saved'] or 0:,.2f}")
sent = events["recap_sent"]
answered = c.execute("SELECT COUNT(DISTINCT tg_id || substr(ts,1,10)) n FROM events WHERE type='recap_answer'").fetchone()["n"]
print(f"Nightly recaps answered:    {answered}/{sent}" + (f" ({100 * answered / sent:.0f}%)" if sent else ""))
print(f"  button taps: {dict(recap_answers)}")
sent, answered = events["checkin_sent"], events["checkin_answer"]
print(f"Meal check-ins answered:    {answered}/{sent}")

# Commitments breakdown (from the buttons in /start)
items = [json.loads(r["commitment_items"] or "{}") for r in c.execute("SELECT commitment_items FROM users")]
listed = [i for i in items if i]
if listed:
    print(f"Commitments listed by {len(listed)}/{users} users (others typed one total):")
    keys = Counter(k for i in listed for k in i)
    for k, n in keys.most_common():
        avg = sum(i[k] for i in listed if k in i) / n
        print(f"  {k:<10} {n:>3} users ({100 * n / len(listed):.0f}%), avg RM{avg:,.2f}")

# Monthly check-ins (payday reviews)
rv = c.execute("SELECT achieved, reason, note, carry FROM reviews").fetchall()
if rv:
    with_goal = [r for r in rv if r["achieved"] is not None]
    hit = sum(r["achieved"] for r in with_goal)
    print(f"Monthly check-ins: {len(rv)}; goals reached {hit}/{len(with_goal)}")
    print("  Why goals were missed:", dict(Counter(r["reason"] for r in rv if r["reason"])))
    answered = [r for r in rv if r["carry"] is not None]
    print(f"  Carried tabung over: {sum(r['carry'] for r in answered)}/{len(answered)}")
    notes = [r["note"] for r in rv if r["note"]]
    if notes:
        print("  Own words:", "; ".join(notes[:10]))
