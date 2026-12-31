# UCMS local edition

Extract the whole folder. Install Python 3.10 or newer. On Windows double-click start.bat or run python app.py in the folder. On Linux or macOS run python3 app.py. No additional packages are required.

Keep the terminal open. The portal opens at http://127.0.0.1:8765/ on this computer. The first launch generates random demo passwords in campus.db.keys beside the app. Each line lists a username followed by a slash and its password. Keep that file private. Use only fictional data. Stop with Ctrl+C. Changes persist in campus.db. To start fresh, extract a new copy in a new directory.

## Walk through the roles

Sign out between roles. Use separate browser profiles for simultaneous sessions.

1. Student — ram and sandip belong to different CSIT semesters. Compare routines, academic contacts, notifications and tasks. Submit a response as ram.
2. Teacher — teacher sees Ram's class and response. math teaches Sandip. Assign a task, record attendance after class starts and submit a score for Ram. The demo allows one assessment per student per lesson.
3. Coordinator — coord can review attendance, record teacher attendance, assign work and verify marks. Schedule a class for Maya Rai starting ten minutes from now, within today in Nepal time. Sign in as ram to see the reminder. Sandip should see no change. Edit or cancel the session from the coordinator routine. Students receive an inbox update. Reminders appear within 15 minutes of class while the dashboard is open, polling every 15 seconds. The routine covers the next seven days. Seed sessions start at 09:00 Nepal time except Saturdays.
4. Receptionist — desk adds and archives programs. Existing records remain accessible. Send a student notice.
5. IT specialist — it can send notices and publish approved results. Neither staff role has a coordinator directory.
6. Chief — chief reviews coordinator activity and approves verified scores. Then use desk or it to publish the score. Check Ram's results, then Sandip's.
7. University — university sees affiliated chief activity and can send notices to the affiliated college.
8. Platform — admin registers institutions and lists affiliations. Independent Summit School has its own accounts prefixed with school- and no university affiliation.

## Tests

Stop the portal first. Run python check.py. This creates an isolated temporary database and uses local HTTP requests on port 8765. The tests exercise authorization, task replies, marks, scheduling, cancellations, attendance, programs, notices and institutional separation.

## Scope

This is a local pilot using Python and SQLite. Each demo teacher has one group and subject. Student placement and staff accounts are seeded. New programs and institutions are registry entries only. Multiple teaching assignments, self-service enrollment, promotion history, recurring schedule editing, push delivery, account administration, production authentication hardening and hosted deployment remain future work. The local credential list and HTTP server are for testing only. Do not expose this server to the internet.
