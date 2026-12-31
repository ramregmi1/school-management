# UCMS · Student, teacher, coordinator, reception and IT portals

UCMS connects a student's current enrollment and subject registrations to a timetable, attendance, coursework and results. Teachers work against the same data through their assigned courses. The Django 5.2 application serves a React and TypeScript client with Tailwind CSS. The original SQLite pilot is preserved in `legacy/` for reference.

## First launch on Windows

1. Extract the entire release ZIP into a writable folder. Use Python 3.12 with **Add Python to PATH** enabled. The first run needs an internet connection for Python packages.
2. If upgrading an old pilot, see **Upgrade** before launching.
3. Double-click `start.bat`. Keep the console open. After setup, visit http://127.0.0.1:8765/.
4. Open the new `portal.keys` in your extracted folder. Each line contains a username, a slash and a randomly generated password. Sign in as **it** for the IT service desk or **desk** for reception. Use different browser profiles for simultaneous sessions. Keep credentials private and do not upload the extracted runtime folder.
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

## IT specialist portal

For a Django upgrade, stop the old server and back up the application directory and database. Extract the release into a fresh folder and copy the existing `db.sqlite3`, `.secret`, `portal.keys` and `private` directory into it. Use the newly built client and a fresh virtual environment. The launcher applies migration `0004_it_support` and keeps existing users. For PostgreSQL, back up the database and private files, run `python manage.py migrate` and restart the web and worker processes.

Sign in with the **it** account. The overview shows active and disabled accounts, unresolved technical tickets, results ready for release and the current mail configuration. The portal checks its connection by loading campus records every 30 seconds when no dialog is open. Refresh manually to see a change immediately.

### Accounts and password recovery

1. In **Accounts**, search by username, account ID, name or email. Filter by student or teacher and account status. Only ordinary student and teacher logins at the signed-in campus are manageable. Staff, superusers, coordinators and other administrative roles are excluded.
2. Choose **Create account** and check the registered email. A private password setup link goes to the account owner. New students can be enrolled through **desk → Students**. Coordinators assign teachers to subjects. Creating a login grants no academic assignment.
3. Choose a row to change the username, end sessions, deactivate or reactivate an account. The account ID, role, recovery address, enrollment and academic records stay intact. Ending sessions takes effect on the next portal request. Reactivation does not restore old sessions.
4. **Reset password** sends a single-use link to the registered address. The link expires in 30 minutes or when the password changes. IT cannot enter a replacement password, redirect recovery mail or view reset tokens through the portal. Reset requests for the same user are limited to one per minute. A trusted administrator must correct a missing or shared email address.

By default, development email is written to `private/email` on the server. On a local demo, open the latest message for the intended test user and use its link in a separate signed-out browser profile. Use SMTP and a reachable HTTPS host for real delivery. Keep the development mailbox private.

### Support, notices and results

- Students, teachers and receptionists use **Technical support** to open tickets, follow up or reopen a resolved issue. Only the requester and their campus IT team can read the conversation through the portals. Leave requests, complaints and coordinator communications are separate.
- Under **Support tickets**, find a ticket, set its priority and assign it to yourself. Send a reply or mark it resolved with a final response. Changes notify the requester. If someone else changed a ticket, refresh before trying again.
- **Notices** sends a campus message to active students, teachers or both. **Activity** lists your last 50 actions.
- **Results** contains only chief-approved items. Confirm the student ID, subject and exam before publishing. The student receives a private notification. IT cannot read or edit scores, verify marks or approve results. The IT and reception portals share the same publication status.
- **System & backups** stores signed copies of this campus's support conversations under `private/support-backups`. Restore only adds missing tickets for eligible owners. Existing conversations stay unchanged. Keep the database, private files and original `.secret` together when upgrading. The signature checks integrity. Protect these files from unauthorized reading. Maintain separate full database and media backups through your deployment administrator.

The IT dashboard and operations use GET and CSRF-protected POST at `/api/office/`. Requesters use `/api/support/`. Campus and user identity come from the session. No external storage or mail service is required for the local demo.

## Receptionist portal

For a Django upgrade, stop the old server and back up its folder. Extract the new release into a separate directory. Copy your existing `db.sqlite3`, `private` folder, `.secret` and `portal.keys` into that directory. Keep the new release's web client. The launcher applies migrations including `0003_reception`. For PostgreSQL, back up your database and private files, run `python manage.py migrate` and restart the web and worker processes. Existing program codes start blank. Previously inactive programs start inactive and can be restored or archived.

Sign in as **desk**. The dashboard shows students, active programs, sections and the number of approved results waiting for publication at your campus. Select a student row to open the record. Use **Refresh records** after another staff member makes changes.

1. **Programs** lets you add a program, set its department, code and level count, or edit an existing program. Choose semester, year or grade. Once sections exist, the type is fixed and the level count must cover every existing section. Deactivating or archiving stops new placements and coordinator changes. Archiving also locks program edits. Both preserve enrollments and history. A trusted administrator assigns the coordinator separately.
2. **Sections** lets you create a section for a specific batch, level and academic year. You can edit an empty section until it has courses or enrollment records.
3. **Admit student** creates a student login and contact record. Enroll immediately by selecting a program, section and roll, or choose **Enroll later**. Copy the private setup link once and share it directly with the student through a trusted channel. It expires after 30 minutes or a password change. On localhost, open it in a separate signed-out browser profile on the same machine. Remote students need a reachable HTTPS deployment. If the link expires, use **Forgot password?** with the registered email.
4. **Students** lets you search by name, ID or roll and filter by program or missing enrollment. Choose **Edit admission** to update the name, birth date or contact information. Account identifiers and the recovery email stay fixed. **Enroll** registers the student for all active subjects in the chosen section. New subjects added later through coordinator allocation also register the current roster. Review elective exceptions with the administrator.
5. **Promote** moves one student to the next level of the same program and batch. Create the destination section first. **Transfer** changes section within a level or moves the student to another program. **Change roll** updates only the current roll. A move replaces the active enrollment in one transaction and preserves prior registrations, attendance and results. The student keeps the same login and receives a notification. For a demo, select Ram and promote from CSIT semester 1 to semester 2, section A with an unused roll.
6. **Results** shows only chief-approved results. Check the student, subject, exam and total, then confirm **Publish result**. The result leaves the queue and the student receives a private notification. Reception cannot change marks. The queue starts empty in the demo. Use teacher, coord and chief in sequence to prepare a result before publishing it with desk.
7. **Notices** sends a message to active students, teachers or both at the current campus. **Activity** lists the last 30 actions of the signed-in receptionist. Coordinator records and other staff members' activity are excluded.

The receptionist client uses authenticated GET and CSRF-protected POST requests to `/api/office/`. The server derives the institution and role from the session. Admission, enrollment, transfer, promotion and publication changes are audited. Setup links are excluded from the directory and audit history.

## Coordinator portal

Use **coord** and its password in the generated key file. On a clean demo, the top-right selector opens CSIT semester 1, section A. The selector only lists sections of active programs assigned to the signed-in coordinator. All dates and hours use Nepal time.

If upgrading from the Django release, stop the old server, back up the whole previous folder, and extract into a fresh directory. Copy your existing db.sqlite3, private folder, .secret and portal.keys into that directory before launch. Do not copy an old web/dist or virtual environment. The launcher applies the coordinator migration and keeps your accounts. For an existing PostgreSQL installation, back up the database and private files and run migrations before restarting web and worker processes. Previous sessions are initially attributed to the course teacher at migration time because the pilot did not store an instructor per session. Earlier attendance entries remain unchanged.

### Try an end-to-end example

1. In **Teacher allocation**, choose a section. Add a subject with its own code and teacher, or reassign an existing one. Adding a subject registers the section's active students. For electives, review registrations in Django administration before publishing. Reassignment transfers course access and future regular classes. Completed sessions and separately assigned cover teachers keep their instructors. An overlapping session or approved leave can block a transfer.
2. In **Class routine → Generate**, pick a start date beyond the sample week. Enter the allowed weekdays, period length, breaks, available rooms and each subject's weekly count. Enter zero for subjects to skip. Preview the proposed classes and publish. The preview lasts 15 minutes. If availability changes, generate another preview.
3. Open the scheduled week. **Edit class** changes a single future session and lets you cancel it or choose a substitute. A substitute sees the session and reminders without access to the full course roster or marks. The coordinator records attendance for that session. Exams, online sessions and individual classes can be added under **Add class**.
4. Open **Attendance** and select a started session. Record the teacher and students together, or edit a single mark. Unmarked students are distinct from absences. The portal rejects stale register changes. Saved marks feed the personal dashboards and reports.
5. In **Assign work**, choose a class and recipient. Target an individual, all registered students, the class teacher, all teachers in the section or the teacher and students together. Add priority, instructions, a deadline and optionally a file. Each recipient gets a separate task. For a section-wide teacher task each teacher gets one copy against one of their courses. The tracker shows late work until a response arrives. Late replies are allowed. Review the response and complete the task or return it with feedback. Older unscoped pilot duties may appear across sections and are excluded from course-level totals.
6. Send a scoped announcement under **Notices**. Check a submission under **Result review** and verify it for the chief. Approval and private publication remain separate.
7. Under **Academic reports**, select a subject or keep the entire section. Students and Teachers include optional date filters, unmarked counts, low-attendance flags and recorded attendance rates. Teacher hours count scheduled sessions, including upcoming classes. Leave and late settings follow institutional policy. Exams and cancelled sessions do not count as teaching hours. Performance uses published marks, a simple average and distinct submitted assignments. Tasks shows per-recipient progress. Use **Export CSV** for Excel or **Print / Save PDF** in your browser.

### Generator behavior

The planner adds classes to a single section. Existing sessions are never overwritten. Weeks are seven-day intervals beginning on the selected date. The planner matches subject quotas to available periods, with at most one new meeting per subject per day. It checks all programs on campus for teacher, room and section conflicts, skips manually excluded dates and events marked closed, and respects approved teacher leave. It uses the first available room from the supplied list. Choose rooms suitable for the activities. Lab capability, room capacity and travel time are not inferred. A plan is limited to 16 weeks and 240 sessions. An infeasible week blocks the entire plan. Publishing repeats the checks and saves all sessions in one transaction.

The portal uses GET and POST /api/coordinator/ for the scoped workspace and actions. GET /api/coordinator/reports/ accepts section, course, start and end. The coordinator has no need for an administrator password. Test against disposable data with python coordinator_browser.py portal.keys after setting up Playwright as described below. This walkthrough publishes classes and changes attendance and tasks.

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
| desk | Manage admissions, student registration, programs and sections, promote students, publish approved results and send notices. |
| it | Manage logins, send password resets, handle technical support, back up tickets, publish approved results and send notices. |
| university | Review chief activity at affiliated institutions. |
| admin | Trusted platform operator with unrestricted Django administration. Never give this account to ordinary institution staff. |

For a result test, use a new assessment name such as Final. Marks have a combined maximum of 100. An unpublished result stays hidden until the last publication step. The example grade thresholds are configurable per institution. GPA is credit-weighted over published assessments and is illustrative. Annual aggregation, retakes and formal transcript rules need institution-specific validation.

For a reminder test, create a session using coord about ten minutes from now in an unused room and time slot. Select the course that includes the student. Sign in as that student and check Notifications. Reschedule or cancel via coord and check the inbox again. Historical dates and exam sessions are listed separately. Dates use Nepal time. The optional Nepali navigation and BS date headings are partial localization. In English mode and on exports, dates normally use AD.

Use the receptionist portal for promotion. Create a separate Course per teaching assignment. Student, teacher and section relationships are validated in the admin. There is no public self-registration.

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

Use a fresh **disposable demo** with the default local email backend for the IT browser test. Run `npm install --no-save --package-lock=false playwright`, then `npx playwright install chromium` or set `CHROMIUM` to a compatible Chrome executable. From the project root run `node it_browser.cjs portal.keys`. The script tests account changes, reads only local demo mail, creates support requests and backups, sends a demo notice and publishes a demo result. It defaults to localhost port 8765. Set `UCMS_TEST_PORT` for an isolated test server.

For the reception browser walkthrough, start a clean disposable demo at `http://127.0.0.1:8765/`. From the project root run `npm install --no-save --package-lock=false playwright`, `npx playwright install chromium` and `node reception_browser.cjs portal.keys`. Alternatively set `CHROMIUM` to an existing Chrome executable. The walkthrough creates synthetic records, sets a password, publishes a result and promotes a student. Keep the demo separate from real data.

Run `python -m pytest -q` on a development system. With PGHOST set, use a dedicated test instance and a database user allowed to create test databases. Never point the tests at a live institution or shared Redis database.

For browser tests, start a **disposable demo** with no real data. Install Playwright using `python -m pip install playwright` and `python -m playwright install chromium`. Run `python browser_check.py portal.keys` while the portal is running. This check saves a draft and creates test assignments. It checks desktop and mobile layouts. The CHROMIUM environment variable can point to a compatible executable. See TESTS.md for release checks.
