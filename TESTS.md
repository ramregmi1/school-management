# UCMS release verification

## IT specialist release

All 60 SQLite tests passed on Windows with Python 3.12 and Django 5.2.20, including 18 new IT tests and 42 regression cases. Django system checks, migration consistency, TypeScript and the Vite production build passed.

| Check | Result |
|---|---|
| Campus and role restrictions, privileged account exclusion, CSRF and authentication | Passed |
| Student and teacher setup, invitation failure rollback, username conflicts and session revocation | Passed |
| Password delivery to the registered address, rate limit, token reuse and session expiry | Passed |
| Technical ticket ownership, assignment, priorities, replies, stale updates, resolution and reopening | Passed |
| Campus support backup, missing-ticket recovery, tamper detection and cross-campus refusal | Passed |
| Notice audience, chief approval, publication without score access and duplicate prevention | Passed |
| Windows SQLite upgrade from 0003 to 0004 and local portal restart | Passed |
| Extracted ZIP, Chrome IT and reception browser walkthroughs | Passed |

The upgrade comparison checked existing user, profile, enrollment, registration, attendance, result, program and class session rows against a pre-upgrade SQLite snapshot. All original column values matched.

The browser tests ran on an isolated demo with a local file mailbox. They checked the IT and reception screens at 375 and 1360 pixels. The workflow included a student invitation, password setup, a mobile support request, IT resolution, ticket backup, reset, sign-out of existing sessions, deactivation, reactivation and a student notice. Authenticated teacher, coordinator and chief calls prepared an approved result. IT published it and the test confirmed that only the intended student received it. The reception walkthrough then passed on the same installation.

PostgreSQL, Redis, live SMTP, external push, physical mobile devices and a first-time installation via start.bat were not tested in this release. Docker was stopped. The earlier release records below describe their own test environments.

## Receptionist release

The SQLite suite passed all 42 tests on Windows with Python 3.12 and Django 5.2.20. This includes 19 receptionist cases and 23 earlier regression tests. Django system checks passed and the model definitions match the migrations. A separate in-memory SQLite upgrade from 0002 to 0003 retained the existing section and both active and inactive program states.

| Check | Result |
|---|---|
| Admission, one-use password setup, first login, student dashboard and teacher roster | Passed |
| Deferred enrollment, contact changes, roll changes and invalid admission rollback | Passed |
| Program lifecycle, section setup, history retention and level validation | Passed |
| Promotion, stale requests, invalid progression, transfer and enrollment history | Passed |
| Campus and role boundaries, coordinator privacy, anonymous requests and CSRF | Passed |
| Approved result publication, unchanged marks, replay protection, notifications and notices | Passed |
| TypeScript check and production client build | Passed |
| Clean ZIP extraction, Windows Python launcher and headless Chrome | Passed |

The browser run used the generated desk credentials on localhost. It checked all seven receptionist screens at 375 and 1360 pixels. On desktop it created a program and section, archived and restored the program, admitted a student, set the password and checked the roster. The teacher, coordinator and chief used authenticated API calls. Reception published through the browser. The student saw the result after publication and kept it when promoted to the second semester.

The test environment used the SQLite dependencies with existing Python libraries and wcwidth 0.2.13 on Windows. Docker was unavailable. PostgreSQL, Redis, the first-time installation through start.bat, outbound email, external push and physical mobile devices were not tested for this release. See README.md for reproduction steps. The records below apply to previous releases.

## Coordinator release

The coordinator suite contained 23 tests, including 11 coordinator tests. The same suite ran against SQLite and against PostgreSQL with Redis. Both passed. The Python environment emitted an AnyIO deprecation warning for pytest. Django reported no system check errors and no migration drift. TypeScript checking and the Vite production build passed.

| Check | Result |
|---|---|
| Weekly matching, holidays, approved leave and teacher capacity | Passed |
| Preview validation, duplicate publication, impossible weeks, cross-program conflicts | Passed |
| Individual scheduling, cancellation, stale edit and notification checks | Passed |
| Course creation, reassignment, historical instructor and one-session cover | Passed |
| Coordinator, program, institution, registration and file boundaries | Passed |
| Combined register, stale attendance, future sessions and rollback | Passed |
| Student rates, teacher rates and published averages | Passed |
| Individual, class and section tasks, file protection, responses and completion | Passed |
| Targeted notices and result verification | Passed |
| Chromium coordinator navigation and CSV download at 1360 and 375 pixels | Passed |
| Student and teacher browser regressions at both widths on the same installation | Passed |
| Clean ZIP desktop workflow including publication, attendance, assignment, student response, feedback and teacher allocation | Passed |

Coordinator browser checks used synthetic users and the Python launcher on Linux. The checks assert horizontal fit, navigation and downloaded CSV contents at both widths. They exercise the edit workflows on desktop. Print-to-PDF uses the browser print dialog and was not independently verified. No real college data, outbound SMTP, external push provider, Windows machine or physical phone was used.

## Previous student and teacher release

The following records describe the earlier baseline.

### Student phase

The student portal was checked before the teacher implementation began. Seven student tests passed in this phase. The student browser walkthrough covered navigation, dashboard rendering and saving a draft on desktop and mobile widths. A stale reminder on a changed deadline was corrected and retested.

### Integrated release

| Check | Outcome |
|---|---|
| Django system checks and migration drift | Passed |
| TypeScript check and Vite production build | Passed |
| SQLite pytest run | 12 passed |
| PostgreSQL with Redis pytest run | 12 passed |
| Chromium, student at 1360 and 375 px | Passed, including draft save |
| Chromium, teacher at 1360 and 375 px | Passed, including assignment creation |
| Clean archive startup on Linux with Python 3.12 | Passed |
| Live teacher assignment notification in another student browser context | Passed |
| Restart and sign in again, see the new assignment | Passed |
| ZIP integrity and exclusions | Passed |

The same 12 tests ran on both databases. They cover ownership and enrollment boundaries, attachment permissions, PDF and calendar export, role denial, session change and cancellation, attendance, progression, profile permissions, correction and leave requests, CSRF, deadline reminders, unpublished results, password recovery, disabled accounts, local email delivery, draft privacy, grading and resubmission, teacher subject scope, materials, approval steps and read-only import of the original SQLite pilot. The Python test environment emitted an unrelated pytest deprecation warning from AnyIO. Test setups use fictional identities.

### Limits

The Windows batch file was not executed on Windows. The underlying Python launcher was tested with installed dependencies. The Docker Compose configuration was parsed, but Docker itself was unavailable. PostgreSQL and Redis ran directly for integration tests. Live third-party push, SMTP, mobile devices, high-load conditions and production security review were not tested. Email delivery tests use Django's test outbox. In-app updates were tested without an external messaging service. Browser checks are smoke tests, not exhaustive interaction coverage.
