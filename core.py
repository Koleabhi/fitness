"""Database, calculations, suggestions and exports (no UI code)."""
import io, json, os, sqlite3, sys, random
from datetime import date, datetime, timedelta
import pandas as pd
from contextvars import ContextVar

DB = os.environ.get("FIT_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fitness.db"))
SURYA = "सूर्यनमस्कार / Surya Namaskar"
FULL = ["वॉर्म-अप / Warm-up 5 min", "Squats", "Push-ups", "Lunges", "Plank"]
# Monday = 0
PLAN = {
 0: ("कार्डिओ + सूर्यनमस्कार / Cardio", ["Warm-up 5 min", f"10–12 {SURYA} (15 min)", "Brisk walk 25–30 min", "शवासन / Shavasana 5 min"]),
 1: ("Strength training", FULL + ["Stretching + pranayama 10 min"]),
 2: ("योग + प्राणायाम / Yoga", [f"6–8 {SURYA}", "Weight-management asanas 30 min", "Pranayama 15 min"]),
 3: ("Cardio + core", ["Brisk walk / skipping / jumping jacks 25–30 min", "Crunches", "Leg raises", "Mountain climbers"]),
 4: ("Strength training", FULL + [f"5–7 {SURYA}", "Stretching 10 min"]),
 5: ("Power yoga + walking", [f"12–15 {SURYA}", "Yoga asanas 20 min", "Evening walk 20–25 min"]),
 6: ("Active recovery", ["Light walk 15–20 min", "Simple stretching 10 min", "अनुलोम विलोम / Anulom Vilom", "Rest and relax"]),
}
DEFAULTS = dict(name="", age=30, gender="Female", height=160.0, start=70.0, target=60.0,
    target_date=str(date.today() + timedelta(180)), steps=7000, water=2.5, sleep=7.5,
    exercise=45, screen_limit=4.0)

USER_DB = ContextVar("USER_DB", default=None)  # set per web request

def db_path():
    return USER_DB.get() or DB

def con():
    c = sqlite3.connect(db_path())
    c.executescript("""CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, data TEXT);
    CREATE TABLE IF NOT EXISTS weight(day TEXT PRIMARY KEY, data TEXT);
    CREATE TABLE IF NOT EXISTS habits(day TEXT PRIMARY KEY, data TEXT);
    CREATE TABLE IF NOT EXISTS workout(day TEXT PRIMARY KEY, data TEXT);""")
    return c

def run(sql, args=()):
    c = con()
    with c:
        rows = c.execute(sql, args).fetchall()
    c.close()
    return rows

def profile():
    r = run("SELECT data FROM settings WHERE id=1")
    return {**DEFAULTS, **(json.loads(r[0][0]) if r else {})}

def save_profile(p):
    run("REPLACE INTO settings VALUES(1,?)", (json.dumps(p),))

def get(table, day):
    r = run(f"SELECT data FROM {table} WHERE day=?", (str(day),))
    return json.loads(r[0][0]) if r else {}

def save(table, day, **data):
    merged = {**get(table, day), **data, "saved_at": datetime.now().isoformat(timespec="seconds")}
    run(f"REPLACE INTO {table} VALUES(?,?)", (str(day), json.dumps(merged)))

def delete(table, day):
    run(f"DELETE FROM {table} WHERE day=?", (str(day),))

def frame(table):
    rows = run(f"SELECT day,data FROM {table} ORDER BY day")
    df = pd.DataFrame([{"day": d, **json.loads(j)} for d, j in rows])
    if df.empty:
        return pd.DataFrame(columns=["day"])
    df["day"] = pd.to_datetime(df["day"])
    return df

def averages(w, freq):
    """freq 'W' (Mon-Sun) or 'M'."""
    if w.empty:
        return pd.DataFrame(columns=["day", "kg"])
    g = w.groupby(w.day.dt.to_period(freq))["kg"].mean().round(2)
    return pd.DataFrame({"day": g.index.start_time, "kg": g.values})

def stats(p, w):
    cur = float(w.kg.iloc[-1]) if len(w) else p["start"]
    m = (p["height"] / 100) ** 2
    goal = p["start"] - p["target"]
    pct = (p["start"] - cur) / goal * 100 if goal > 0 else 0
    return dict(current=cur, bmi=round(cur / m, 1), low=round(18.5 * m, 1), high=round(24.9 * m, 1),
        goal=round(goal, 1), left=round(max(cur - p["target"], 0), 1), pct=round(min(max(pct, 0), 100), 1),
        target_bmi=round(p["target"] / m, 1))

def consistency(wo, start, end):
    """Percent of days done (partial = half), counting from the first workout record."""
    if wo.empty:
        return None
    start = max(pd.Timestamp(start), wo.day.min())
    days = (pd.Timestamp(end) - start).days + 1
    if days <= 0:
        return None
    x = wo[(wo.day >= start) & (wo.day <= pd.Timestamp(end))]
    score = x.status.map({"Completed": 1, "Partial": .5}).fillna(0).sum()
    return round(score / days * 100)

def between(df, start, end):
    return df if df.empty else df[(df.day >= pd.Timestamp(start)) & (df.day <= pd.Timestamp(end))]

def mean(df, col):
    if col not in df or df[col].dropna().empty:
        return None
    return round(float(df[col].mean()), 1)

def suggestions(p, w, h, wo, today=None):
    today = today or date.today()
    out, wk = [], averages(w, "W")
    if len(wk) >= 3 and wk.kg.tail(3).max() - wk.kg.tail(3).min() < .2 and p["start"] > p["target"]:
        out.append("Weekly average is flat for 3 weeks. Review meals, daily steps and workout consistency.")
    if len(wk) >= 3 and (wk.kg.iloc[-3] - wk.kg.iloc[-1]) / 2 > 1:
        out.append("Weight is falling faster than 1 kg a week. Eat enough and consider seeing a doctor or dietitian.")
    c = consistency(wo, today - timedelta(7), today - timedelta(1))
    if c is not None and c < 60:
        out.append("Several workouts were missed. Pick a fixed time; a shorter session still counts.")
    r = between(h, today - timedelta(6), today)
    for col, goal, msg in [("water", p["water"], "Water is below your goal. Keep a bottle nearby."),
                           ("sleep", p["sleep"], "Sleep is below your goal. Try a fixed bedtime."),
                           ("steps", p["steps"], "Steps are below your goal. Add a short walk after a meal.")]:
        v = mean(r, col)
        if v is not None and v < goal:
            out.append(msg)
    v = mean(r, "screen")
    if v is not None and v > p["screen_limit"]:
        out.append("Screen time is over your limit. Try no phone at meals and before sleep.")
    return out

def excel():
    b = io.BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as x:
        for t in ("weight", "habits", "workout"):
            frame(t).to_excel(x, sheet_name=t, index=False)
    return b.getvalue()

def pdf(title, rows):
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b)
    c.setFont("Helvetica-Bold", 16); c.drawString(50, 800, title); c.setFont("Helvetica", 12)
    for i, (k, v) in enumerate(rows):
        c.drawString(50, 765 - 22 * i, f"{k}: {'no data' if v is None else v}")
    c.save()
    return b.getvalue()

def restore(blob):
    tmp = DB + ".new"
    with open(tmp, "wb") as f:
        f.write(blob)
    try:
        c = sqlite3.connect(tmp)
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
        c.close()
        if not {"settings", "weight", "habits", "workout"} <= names:
            raise ValueError("This is not a backup from this app.")
        if os.path.exists(DB):
            os.replace(DB, DB + ".before_restore")
        os.replace(tmp, DB)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

def calendar(reminders):
    """reminders: list of (title, 'HH:MM', rrule). Returns .ics text with alarms."""
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//fitness//EN"]
    for i, (title, t, rule) in enumerate(reminders):
        d = date.today()
        if "BYDAY=SA" in rule:
            d += timedelta((5 - d.weekday()) % 7)
        out += ["BEGIN:VEVENT", f"UID:fit{i}@local", f"DTSTAMP:{datetime.now():%Y%m%dT%H%M%S}",
                f"DTSTART:{d:%Y%m%d}T{t.replace(':', '')}00", "DURATION:PT10M", f"RRULE:{rule}",
                f"SUMMARY:{title}", "BEGIN:VALARM", "TRIGGER:PT0M", "ACTION:DISPLAY",
                f"DESCRIPTION:{title}", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(out + ["END:VCALENDAR"]) + "\r\n"

def sample():
    for i in range(60):
        d = date.today() - timedelta(59 - i)
        save("weight", d, kg=round(70 - i * .05 + random.uniform(-.3, .3), 1))
        save("habits", d, steps=random.randint(4000, 9000), water=round(random.uniform(1.5, 3), 1),
             sleep=round(random.uniform(6, 8), 1), screen=round(random.uniform(2, 6), 1))
        save("workout", d, status=random.choice(["Completed", "Completed", "Partial", "Skipped"]), minutes=40)

if __name__ == "__main__" and sys.argv[1:] == ["sample"]:
    DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample.db")
    sample(); print("Created", DB)
