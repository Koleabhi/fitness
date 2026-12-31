import os, tempfile
os.environ["FIT_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from datetime import date
import core

core.sample()
p, w, h, wo = core.profile(), core.frame("weight"), core.frame("habits"), core.frame("workout")
assert len(w) == 60 and len(core.averages(w, "W")) >= 9
assert core.stats({**p, "height": 160}, w.assign(kg=64.0))["bmi"] == 25.0
assert core.stats(p, w.assign(kg=65.0))["pct"] == 50.0
assert 0 <= core.consistency(wo, date.today(), date.today()) <= 100
assert isinstance(core.suggestions(p, w, h, wo), list)
assert core.excel()[:2] == b"PK" and core.pdf("t", [("a", None)])[:4] == b"%PDF"
assert "BEGIN:VALARM" in core.calendar([("x", "07:00", "FREQ=DAILY")])
blob = open(core.DB, "rb").read()
core.delete("weight", date.today()); core.restore(blob)
assert len(core.frame("weight")) == 60
try:
    core.restore(b"junk"); raise SystemExit("bad backup accepted")
except Exception:
    assert len(core.frame("weight")) == 60
print("All core tests passed")
