"""Web version of My Fitness. Reuses core.py and the same fitness.db."""
import io, json, sys
from datetime import date, timedelta
from flask import Flask, jsonify, request, send_file, session
import core
import auth

app = Flask(__name__)
auth.setup(app)

def plan():
    r = core.run("SELECT data FROM settings WHERE id=2")
    return json.loads(r[0][0]) if r else [list(core.PLAN[i]) for i in range(7)]

@app.get("/")
def home():
    return app.send_static_file("index.html")

@app.get("/api/state")
def state():
    p, w, h, wo = core.profile(), core.frame("weight"), core.frame("habits"), core.frame("workout")
    today = date.today()
    def week(offset):
        end = today - timedelta(offset)
        r = core.between(h, end - timedelta(6), end)
        return {k: core.mean(r, k) for k in ("steps", "water", "sleep", "screen")}
    days = [today - timedelta(i) for i in range(6, -1, -1)]
    logs = [core.get("habits", d) for d in days]
    return jsonify(user=session["name"], now=week(0), before=week(7),
        series={k: [x.get(k) for x in logs] for k in ("steps", "water", "sleep", "screen")},
        profile=p, history={str(r.day.date()): r.status for r in wo.tail(60).itertuples()} if "status" in wo else {}, stats=core.stats(p, w), plan=plan(), weekday=today.weekday(),
        habits=core.get("habits", today), workout=core.get("workout", today),
        weights=[[str(r.day.date()), r.kg] for r in w.tail(30).itertuples()],
        consistency=core.consistency(wo, today - timedelta(6), today),
        tips=core.suggestions(p, w, h, wo))

# get_json() accepts only JSON requests, so other websites cannot post forms here
@app.post("/api/<kind>")
def save(kind):
    d, today = request.get_json(), date.today()
    try:
        if kind == "weight":
            kg = float(d["kg"])
            assert 25 <= kg <= 300, "Weight must be 25 to 300 kg."
            core.save("weight", today, kg=kg)
        elif kind == "habits":
            core.save("habits", today, **{k: float(d[k]) for k in ("steps", "water", "sleep", "screen") if d.get(k) not in (None, "")})
        elif kind == "workout":
            done, total = d["done"], len(plan()[today.weekday()][1])
            status = "Skipped" if not done else "Completed" if len(done) >= total else "Partial"
            core.save("workout", today, done=done, status=status, minutes=int(d.get("minutes") or 0))
        elif kind == "plan":
            new = [[str(t)[:80], [str(x)[:120] for x in items][:20]] for t, items in d["plan"]]
            assert len(new) == 7, "A plan needs 7 days."
            core.run("REPLACE INTO settings VALUES(2,?)", (json.dumps(new),))
        elif kind == "prefs":
            assert d.get("lang") in ("en", "hi", "mr") and d.get("theme") in ("system", "light", "dark")
            core.save_profile({**core.profile(), "lang": d["lang"], "theme": d["theme"]})
        elif kind == "profile":
            p = core.profile()
            p.update({k: float(d[k]) for k in ("height", "start", "target", "water", "steps", "sleep")})
            assert 100 <= p["height"] <= 250, "Height must be 100 to 250 cm."
            assert core.stats(p, core.frame("weight"))["target_bmi"] >= 18.5, "That target is underweight for your height."
            core.save_profile(p)
        else:
            return jsonify(error="Unknown action"), 404
    except (AssertionError, KeyError, ValueError, TypeError) as e:
        return jsonify(error=str(e) or "Check the values."), 400
    return jsonify(ok=True)

@app.get("/export/<kind>")
def export(kind):
    if kind == "excel":
        return send_file(io.BytesIO(core.excel()), as_attachment=True, download_name="fitness.xlsx")
    core.con().close()
    return send_file(core.db_path(), as_attachment=True, download_name=f"backup-{date.today()}.db")

if __name__ == "__main__":
    if sys.argv[1:2] == ["reset"]:
        sys.exit(auth.reset(sys.argv[2]))
    app.run(host="0.0.0.0", port=8501)
