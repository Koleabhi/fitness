# My Fitness

New web interface: double-click start.bat and open http://localhost:8501. Old Streamlit screens: `py -m streamlit run app.py`.

## Windows
1. Install Python 3.11 or newer from python.org (tick "Add to PATH").
2. Unzip, then double-click `start.bat` (the first run needs internet).
3. Open http://localhost:8501. For a shortcut: right-click start.bat > Send to > Desktop.

## Android
1. Keep the PC running the app, with the phone on the same home Wi-Fi.
2. On the PC run `ipconfig` and note the IPv4 address.
3. In Chrome on the phone open http://THAT-ADDRESS:8501, then menu > Add to Home screen.

Both devices use the same data (stored on the PC). The phone does not work when the PC is off.
There is no password: use only on your own Wi-Fi, never on public networks.

## Reminders
Settings > download reminders.ics, then import it into Google Calendar (calendar.google.com > Settings > Import)
or open it in Outlook. Check that notifications are on. Re-importing may create duplicates.

## Sample data and tests
`py core.py sample`, then `set FIT_DB=sample.db` and `py -m streamlit run app.py`. Tests: `py test_core.py`.

## Files
core.py (database tables, calculations, exports), app.py (screens), test_core.py.
The database fitness.db is created automatically. Back it up from Settings.

## Light / dark
Top-right menu > Settings > theme.

## Troubleshooting
- `py` not found: reinstall Python with "Add to PATH".
- Phone cannot connect: same Wi-Fi; allow Python through Windows Firewall for private networks.
- Port busy: add `--server.port 8502`.

## Not included yet
Offline Android APK, automatic Android usage-stats access, push notifications from the app itself,
full Marathi translation (profile, reminders and reports are in English), calorie/protein fields.

Accounts: create yours first; it receives a copy of fitness.db. Back up users.db, user_*.db and secret.key. Forgot password: `py server.py reset NAME`. Home Wi-Fi only (no HTTPS). The old Streamlit screens have no login.
