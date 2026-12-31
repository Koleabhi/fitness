"""Accounts. Each user gets a separate fitness database file, so data cannot mix."""
import os, re, secrets, shutil, sqlite3, time, getpass
from contextlib import closing
from datetime import timedelta
from flask import jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash
import core

HOME = os.path.dirname(os.path.abspath(core.DB))
USERS = os.path.join(HOME, "users.db")
fails = {}

def q(sql, args=()):
    with closing(sqlite3.connect(USERS)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL COLLATE NOCASE, hash TEXT NOT NULL)")
        return c.execute(sql, args).fetchall()

def secret():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(HOME, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read()

def user_db(uid):
    return os.path.join(HOME, f"user_{int(uid)}.db")

def reset(name):
    pw = getpass.getpass("New password: ")
    if len(pw) < 8 or not q("SELECT 1 FROM users WHERE name=?", (name,)):
        return "Not changed: unknown user, or password under 8 characters."
    q("UPDATE users SET hash=? WHERE name=?", (generate_password_hash(pw), name))
    print("Password changed")

def setup(app):
    app.secret_key = secret()
    app.config.update(SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(days=14))

    @app.before_request
    def guard():
        core.USER_DB.set(None)
        uid = session.get("uid")
        if uid:
            core.USER_DB.set(user_db(uid))
        elif request.path.startswith(("/api/", "/export/")):
            return jsonify(error="Please log in."), 401

    @app.post("/auth/<action>")
    def account(action):
        d = request.get_json()  # rejects cross-site form posts
        if action == "logout":
            session.clear()
            return jsonify(ok=True)
        name, pw = str(d.get("user", "")).strip(), str(d.get("password", ""))
        if action == "register":
            if not re.fullmatch(r"\w{3,30}", name) or not 8 <= len(pw) <= 128:
                return jsonify(error="Use a 3–30 character username (letters, numbers, _) and a password of 8 or more."), 400
            try:
                q("INSERT INTO users(name,hash) VALUES(?,?)", (name, generate_password_hash(pw)))
            except sqlite3.IntegrityError:
                return jsonify(error="That username is taken."), 400
        else:
            key = (request.remote_addr, name.lower())
            recent = [t for t in fails.get(key, []) if time.time() - t < 300]
            if len(recent) >= 5:
                return jsonify(error="Too many tries. Wait 5 minutes."), 429
        r = q("SELECT id,hash,name FROM users WHERE name=?", (name,))
        if not r or not check_password_hash(r[0][1], pw):
            fails[key] = recent + [time.time()]
            return jsonify(error="Wrong username or password."), 401
        uid = r[0][0]
        # Migration: the first account gets a copy of the old records; the original stays untouched
        if action == "register" and uid == 1 and os.path.exists(core.DB):
            shutil.copy2(core.DB, user_db(uid))
        session.clear()
        session.permanent = True
        session.update(uid=uid, name=r[0][2])
        return jsonify(ok=True)
