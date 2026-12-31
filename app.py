from datetime import date, time, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st
import core

st.set_page_config(page_title="माझा फिटनेस / My Fitness", page_icon="🌿", layout="wide")
L = st.sidebar.radio("भाषा / Language", ["मराठी", "English"]) == "मराठी"
def t(mr, en): return mr if L else en
pages = {"home": t("मुख्य पान", "Home"), "weight": t("वजन", "Weight"), "habits": t("सवयी आणि स्क्रीन टाइम", "Habits & screen time"),
         "exercise": t("व्यायाम", "Exercise"), "reports": t("अहवाल", "Reports"), "settings": t("सेटिंग्ज", "Settings")}
page = st.sidebar.radio(t("मेनू", "Menu"), list(pages), format_func=pages.get)
st.title(pages[page])
p, w, h, wo = core.profile(), core.frame("weight"), core.frame("habits"), core.frame("workout")
today = date.today()

def chart(df, y, title, kind=px.line):
    if y in df and not df.empty:
        st.plotly_chart(kind(df, x="day", y=y, title=title))

if page == "home":
    s = core.stats(p, w)
    a, b = st.columns(2)
    a.metric(t("सध्याचे वजन", "Current weight"), f"{s['current']} kg")
    b.metric("BMI", s["bmi"])
    a.metric(t("बाकी", "Left to lose"), f"{s['left']} kg")
    b.metric(t("लक्ष्य पूर्ण", "Goal achieved"), f"{s['pct']}%")
    st.progress(s["pct"] / 100)
    st.caption(f"{p['start']} → {p['target']} kg by {p['target_date']}. BMI 18.5–24.9 = {s['low']}–{s['high']} kg "
               "(a lower upper limit, about 23, is often used for Indians).")
    title, items = core.PLAN[today.weekday()]
    st.subheader(t("आजचा व्यायाम", "Today's workout") + f": {title}")
    st.write("\n".join(f"- {i}" for i in items))
    d = core.get("habits", today)
    goals = [(d.get(k) or 0) >= p[g] for k, g in (("steps", "steps"), ("water", "water"), ("sleep", "sleep"))]
    goals.append(core.get("workout", today).get("status") == "Completed")
    st.metric(t("आजचा सवय स्कोअर", "Today's habit score"), f"{sum(goals)}/4")
    st.subheader(t("सूचना", "Suggestions"))
    for msg in core.suggestions(p, w, h, wo) or [t("अजून सूचना नाहीत. नोंदी करत राहा.", "No suggestions yet. Keep logging.")]:
        st.info(msg)

elif page == "weight":
    day = st.date_input(t("तारीख", "Date"), today, max_value=today)
    kg = st.number_input("kg", 25.0, 300.0, float(core.get("weight", day).get("kg", core.stats(p, w)["current"])), .1, key=f"kg{day}")
    if st.button(t("जतन करा", "Save weight"), type="primary"):
        core.save("weight", day, kg=kg); st.rerun()
    if st.checkbox(t("या तारखेची नोंद हटवायची", "I want to delete this date's entry")) and st.button(t("हटवा", "Delete")):
        core.delete("weight", day); st.rerun()
    if not w.empty:
        a, b = st.columns(2)
        a.metric(t("किमान", "Lowest"), f"{w.kg.min()} kg"); b.metric(t("कमाल", "Highest"), f"{w.kg.max()} kg")
        fig = px.line(w, x="day", y="kg", markers=True)
        fig.add_hline(y=p["target"], line_dash="dash", annotation_text="Target")
        st.plotly_chart(fig)
        chart(core.averages(w, "W"), "kg", t("साप्ताहिक सरासरी (खरा कल)", "Weekly average (the real trend)"))
        chart(core.averages(w, "M"), "kg", t("मासिक सरासरी", "Monthly average"), px.bar)
        st.dataframe(w.assign(change=w.kg.diff().round(1))[["day", "kg", "change"]].iloc[::-1], hide_index=True)

elif page == "habits":
    day = st.date_input(t("तारीख", "Date"), today, max_value=today)
    d = core.get("habits", day)
    with st.form(f"h{day}"):
        def num(k, label, top, step=.5):
            return st.number_input(label, type(step)(0), type(step)(top), type(step)(d.get(k) or 0), step, key=f"{k}{day}")
        v = dict(steps=num("steps", t("पावले", "Steps"), 100000, 500), water=num("water", t("पाणी (L)", "Water (L)"), 8.0, .25),
                 sleep=num("sleep", t("झोप (तास)", "Sleep (h)"), 16.0),
                 quality=st.select_slider(t("झोपेचा दर्जा", "Sleep quality"), ["Poor", "OK", "Good"], d.get("quality", "OK")),
                 mood=st.slider(t("मूड / ऊर्जा", "Mood / energy"), 1, 5, d.get("mood", 3)),
                 sitting=num("sitting", t("बसून (तास)", "Sitting (h)"), 20.0))
        for k, label in (("breakfast", "न्याहारी / Breakfast"), ("lunch", "दुपारचे / Lunch"), ("dinner", "रात्रीचे / Dinner"), ("snacks", "खाऊ / Snacks")):
            v[k] = st.text_input(label, d.get(k, ""))
        v["produce"] = num("produce", t("फळे-भाज्या (वाट्या)", "Fruit & veg (servings)"), 20, 1)
        st.subheader(t("मोबाईल स्क्रीन टाइम (तास)", "Phone screen time (hours)"))
        for k, label in (("social", "Social media"), ("fun", "Entertainment"), ("study", "Education"), ("work", "Work"), ("other", "Other")):
            v[k] = num(k, label, 24.0, .25)
        if st.form_submit_button(t("जतन करा", "Save day"), type="primary"):
            v["screen"] = sum(v[k] for k in ("social", "fun", "study", "work", "other"))
            # zero means "not recorded", so it does not drag averages down
            core.save("habits", day, **{k: (None if x == 0 else x) for k, x in v.items()} | {k: v[k] or "" for k in ("breakfast", "lunch", "dinner", "snacks")})
            st.success(t("जतन झाले", "Day saved"))
    if (core.get("habits", day).get("screen") or 0) > p["screen_limit"]:
        st.warning(t("स्क्रीन मर्यादा ओलांडली", "Over your screen-time limit"))

elif page == "exercise":
    day = st.date_input(t("तारीख", "Date"), today, max_value=today)
    title, items = core.PLAN[day.weekday()]
    d = core.get("workout", day)
    st.subheader(title)
    done = [i for i in items if st.checkbox(i, i in d.get("done", []), key=f"{day}{i}")]
    mins = st.number_input(t("मिनिटे", "Minutes"), 0, 240, d.get("minutes", 0), 5, key=f"m{day}")
    skip = st.checkbox(t("आज वगळले", "Skipped"), d.get("status") == "Skipped", key=f"s{day}")
    if st.button(t("जतन करा", "Save workout"), type="primary"):
        status = "Skipped" if skip or not done else "Completed" if len(done) == len(items) else "Partial"
        core.save("workout", day, done=done, minutes=mins, status=status); st.success(status)
    st.caption("Increase reps or time slowly. Stop if you feel pain, chest discomfort or dizziness.")
    wo = core.frame("workout")
    if not wo.empty:
        st.metric(t("७ दिवसांचे सातत्य", "7-day consistency"), f"{core.consistency(wo, today - timedelta(6), today)}%")
        hist = wo.set_index("day").reindex(pd.date_range(wo.day.min(), today)).rename_axis("day").reset_index()
        hist["status"] = hist.status.fillna("Missed")
        st.plotly_chart(px.bar(hist.tail(30), x="day", y="minutes", color="status"))
        st.dataframe(hist[["day", "status", "minutes"]].iloc[::-1], hide_index=True)

elif page == "reports":
    a = st.date_input(t("कालावधी", "Period"), (today - timedelta(29), today), max_value=today, format="DD/MM/YYYY")
    if len(a) == 2:
        start, end = a
        ww, hh, x = core.between(w, start, end), core.between(h, start, end), core.between(wo, start, end)
        wk = core.averages(ww, "W")
        rows = [("Weekly average change (kg)", round(float(wk.kg.iloc[-1] - wk.kg.iloc[0]), 2) if len(wk) > 1 else None),
                ("Exercise consistency (%)", core.consistency(wo, start, end)),
                ("Exercise minutes", int(x.minutes.sum()) if "minutes" in x else None),
                ("Average steps", core.mean(hh, "steps")), ("Average water (L)", core.mean(hh, "water")),
                ("Average sleep (h)", core.mean(hh, "sleep")), ("Average screen time (h)", core.mean(hh, "screen"))]
        st.table(pd.DataFrame(rows, columns=["Measure", "Value"]).astype(str))
        for col, name in (("water", "Water (L)"), ("sleep", "Sleep (h)"), ("screen", "Screen time (h)"), ("steps", "Steps")):
            chart(hh, col, name, px.bar)
        if "screen" in hh and "minutes" in x and not x.empty:
            m = hh.merge(x, on="day")
            st.plotly_chart(px.scatter(m, x="screen", y="minutes", title="Screen time vs exercise"))
        st.download_button("PDF", core.pdf(f"Fitness report {start} to {end}", rows), "report.pdf")
        st.download_button("Excel (all data)", core.excel(), "fitness.xlsx")
        for name in ("weight", "habits", "workout"):
            st.download_button(f"CSV: {name}", core.frame(name).to_csv(index=False), f"{name}.csv")

else:
    with st.form("profile"):
        new = {"name": st.text_input("Name", p["name"]), "age": st.number_input("Age", 18, 100, p["age"]),
               "gender": st.selectbox("Gender", ["Female", "Male", "Other"], ["Female", "Male", "Other"].index(p["gender"]))}
        for k, label in (("height", "Height (cm)"), ("start", "Starting weight (kg)"), ("target", "Target weight (kg)"),
                         ("water", "Water goal (L)"), ("sleep", "Sleep goal (h)"), ("screen_limit", "Screen limit (h)")):
            new[k] = st.number_input(label, 0.5, 300.0, float(p[k]))
        new["steps"] = st.number_input("Step goal", 500, 50000, p["steps"], 500)
        new["exercise"] = st.number_input("Exercise goal (min)", 5, 180, p["exercise"], 5)
        new["target_date"] = str(st.date_input("Target date", date.fromisoformat(p["target_date"])))
        if st.form_submit_button("Save profile", type="primary"):
            if core.stats(new, w)["target_bmi"] < 18.5:
                st.error("That target is underweight for your height. Choose a higher target.")
            else:
                core.save_profile(new); st.success("Profile saved. Current weight comes from your latest weight entry.")
    st.subheader(t("रिमाइंडर", "Reminders"))
    reminders = []
    for title, hm, rule in [("Weigh yourself", "07:00", "FREQ=DAILY"), ("Morning exercise", "07:15", "FREQ=WEEKLY;BYDAY=SU,MO,TU,WE,TH,FR"),
                            ("Saturday evening yoga + walk", "18:00", "FREQ=WEEKLY;BYDAY=SA"), ("Drink water", "11:00", "FREQ=DAILY"),
                            ("Log meals", "14:00", "FREQ=DAILY"), ("Check screen time", "20:00", "FREQ=DAILY"),
                            ("Log your day", "21:30", "FREQ=DAILY"), ("Bedtime", "22:30", "FREQ=DAILY")]:
        if st.toggle(title, True):
            at = st.time_input(title, time.fromisoformat(hm), label_visibility="collapsed")
            reminders.append((title, at.strftime("%H:%M"), rule))
    st.download_button("Download reminders for your calendar (.ics)", core.calendar(reminders), "reminders.ics")
    st.subheader(t("बॅकअप", "Backup and restore"))
    core.con().close()
    with open(core.DB, "rb") as f:
        st.download_button("Download backup", f.read(), f"backup-{today}.db")
    up = st.file_uploader("Restore a backup (.db)", type="db")
    if up and st.button("Replace my data with this backup"):
        try:
            core.restore(up.getvalue()); st.success("Restored")
        except Exception as e:
            st.error(f"Could not restore: {e}")
    csv = st.file_uploader("Import CSV with a 'day' column (YYYY-MM-DD) and 'kg' or 'screen'", type="csv")
    if csv and st.button("Import"):
        try:
            df = pd.read_csv(csv)
            col, table = ("kg", "weight") if "kg" in df else ("screen", "habits")
            rows = [(pd.to_datetime(r.day, format="ISO8601").date(), float(getattr(r, col))) for r in df.dropna(subset=["day", col]).itertuples()]
            for day, val in rows:
                core.save(table, day, **{col: val})
            st.success(f"Imported {len(rows)} rows")
        except Exception as e:
            st.error(f"Could not import: {e}")
