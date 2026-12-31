# UCMS · Student and teacher portals

UCMS connects a student's current enrollment and subject registrations to a timetable, attendance, coursework and results. Teachers work against the same data through their assigned courses. The Django 5.2 application serves a React and TypeScript client with Tailwind CSS. The original SQLite pilot is preserved in `legacy/` for reference.

## First launch on Windows

1. Extract the entire release ZIP into a writable folder. Use Python 3.12 with **Add Python to PATH** enabled. The first run needs an internet connection for Python packages.
2. If upgrading an old pilot, see **Upgrade** before launching.
3. Double-click `start.bat`. Keep the console open. After setup, visit http://127.0.0.1:8765/.
4. Open the new `portal.keys` in your extracted folder. Each line contains a username, a slash and a randomly generated password. Sign in as **ram** first, then **teacher**. Use different browser profiles for simultaneous sessions. Keep credentials private and do not upload the extracted runtime folder.
5. Close with Ctrl+C. The local SQLite database, private attachments and generated credentials remain on this computer. The launcher never resets existing accounts.

The release ZIP includes the compiled client. A GitHub checkout requires Node.js 22 and npm for the first build. The launcher runs the build automatically if missing. Rebuild after changing UI source using `cd web && npm ci && npm run build`.

On Linux or macOS, run the following from the project root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python launch.py
```

## Upgrade an existing pilot

Back up the original project and stop its server. Place **a copy** of campus.db in the new root before first launch. Do not copy the old key file. The launcher imports a pilot only into an empty installation. For manual setup run migrations followed by `python manage.py import_pilot /path/to/campus.db` on an empty database. The command prints replacement passwords. Save them securely. Never use a shared terminal for this.

The importer reads the source in read-only mode, maps users, programs, sections, courses, lessons, attendance, notifications, tasks, replies, audit history and results. Passwords and sessions are not migrated. Pilot totals become external marks with an assessment label per session. Missing academic years and batches receive the label Pilot. Add official contact addresses, academic year, batch and department details through the administrator before using real workflows. A new demo installation uses synthetic students, grades and example.test emails.

## Try the workflow

| Account | What to check |
|---|---|
| ram | CSIT semester 1, section A. View the routine and countdown, save a draft, upload work, check attendance and export a report. |
| hari, sandip | Compare another section and another semester. |
| sita, rita | Check another program and an independent school. |
| teacher | Maya teaches C Programming and Business Statistics. Change teaching assignments to switch the roster. Record attendance for a started class, assign work and review submissions. |
| math | Check that another teacher cannot access Maya's coursework. |
| coord | Assign duties, change a class, record staff attendance and verify submitted results. |
| chief | Approve verified marks, review requests and monitor coordinator activity. |
| desk, it | Publish approved results and send notices. Reception can also add and archive programs. |
| university | Review chief activity at affiliated institutions. |
| admin | Trusted platform operator with unrestricted Django administration. Never give this account to ordinary institution staff. |

For a result test, use a new assessment name such as Final. Marks have a combined maximum of 100. An unpublished result stays hidden until the last publication step. The example grade thresholds are configurable per institution. GPA is credit-weighted over published assessments and is illustrative. Annual aggregation, retakes and formal transcript rules need institution-specific validation.

For a reminder test, create a session using coord about ten minutes from now in an unused room and time slot. Select the course that includes the student. Sign in as that student and check Notifications. Reschedule or cancel via coord and check the inbox again. Historical dates and exam sessions are listed separately. Dates use Nepal time. The optional Nepali navigation and BS date headings are partial localization. In English mode and on exports, dates normally use AD.

For promotion, use the trusted Django administration interface to end the old enrollment, add one active enrollment for the new section and create the appropriate subject registrations. Old results and historical attendance remain attached to the original records. Create a separate Course per teaching assignment. Student, teacher and section relationships are validated in the admin. There is no public self-registration.

## Deployment options

Local launch uses SQLite, Django session authentication, an in-process Channels layer, a 30-second reminder sweep and periodic browser refresh as fallback. While the server is off, local reminders cannot run. Password resets and email updates default to a private development mailbox in private/email. Never expose that directory.

Docker Compose uses PostgreSQL, Redis, Daphne, Celery worker and Beat. Create a private .env containing two different, high-entropy values for SECRET_KEY and PGPASSWORD. The following brings up the web service and database first.

```sh
docker compose up -d --build web
docker compose logs web
# After migrations, choose ONE initialization option for an empty database.
docker compose exec web python manage.py demo
# For a non-demo installation use createsuperuser instead of demo.
docker compose up -d worker beat
```

Keep the demo command's printed credentials private. Users created by createsuperuser enter /admin/ directly. Configure HOSTS for your actual domain. Use HTTPS with secure cookies, set HTTPS=1 in the server environment and configure a trusted reverse proxy including WebSocket forwarding before hosted use. Review upload scanning, backups, school privacy and retention rules, admin privileges, rate limits, static asset serving and institutional grading policy before production. This is a pilot release.

Optional external services use SMTP_HOST, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL (TLS on port 587) and VAPID_PUBLIC, VAPID_PRIVATE and VAPID_CONTACT (mailto URI). Use matching URL-safe public and private VAPID key material. Browser push needs HTTPS or localhost, notification permission, a supported endpoint and a running sender. Email and push send generic messages only. Full details remain in the authenticated portal. The enrollment and subject filters are applied server-side. A user may register one push subscription at a time.

## Verification

Run `python -m pytest -q` on a development system. With PGHOST set, use a dedicated test instance and a database user allowed to create test databases. Never point the tests at a live institution or shared Redis database.

For browser tests, start a **disposable demo** with no real data. Install Playwright using `python -m pip install playwright` and `python -m playwright install chromium`. Run `python browser_check.py portal.keys` while the portal is running. This check saves a draft and creates test assignments. It checks desktop and mobile layouts. The CHROMIUM environment variable can point to a compatible executable. See TESTS.md for release checks.
