import os, tempfile
os.environ["FIT_DB"] = os.path.join(tempfile.mkdtemp(), "fitness.db")
import core, server
core.save("weight", "2026-12-01", kg=71.0)  # old single-user data
a, b = server.app.test_client(), server.app.test_client()
assert a.get("/api/state").status_code == 401 and a.get("/export/backup").status_code == 401
cred = {"user": "asha", "password": "longpassword"}
assert a.post("/auth/register", json=cred).status_code == 200
assert a.get("/api/state").json["stats"]["current"] == 71.0   # migrated
assert b.post("/auth/register", json={**cred, "user": "ravi"}).status_code == 200
assert b.get("/api/state").json["weights"] == []              # isolated
assert b.post("/api/weight", json={"kg": 80}).status_code == 200
assert a.get("/api/state").json["stats"]["current"] == 71.0
assert a.post("/auth/register", json=cred).status_code == 400
a.post("/auth/logout", json={})
assert a.get("/api/state").status_code == 401
assert a.post("/auth/login", json={**cred, "password": "wrongpassword"}).status_code == 401
assert a.post("/auth/login", json=cred).status_code == 200
assert a.get("/export/excel").status_code == 200 and a.get("/export/backup").status_code == 200
print("All server tests passed")
