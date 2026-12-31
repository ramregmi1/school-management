# UCMS release checks

## Student phase

The student portal was checked before the teacher implementation began. Seven student tests passed in this phase. The student browser walkthrough covered navigation, dashboard rendering and saving a draft on desktop and mobile widths. A stale reminder on a changed deadline was corrected and retested.

## Integrated release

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

## Limits

The Windows batch file was not executed on Windows. The underlying Python launcher was tested with installed dependencies. The Docker Compose configuration was parsed, but Docker itself was unavailable. PostgreSQL and Redis ran directly for integration tests. Live third-party push, SMTP, mobile devices, high-load conditions and production security review were not tested. Email delivery tests use Django's test outbox. In-app updates were tested without an external messaging service. Browser checks are smoke tests, not exhaustive interaction coverage.
