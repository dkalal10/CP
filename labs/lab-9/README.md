# Lab 9: NetPulse - Authentication & Secure Coding

## Purpose and design

This lab extends the existing FastAPI, SQLAlchemy, SQLite and React application from [Lab 7](../lab-7/README.md), not the separate Django project. See the [security assessment](../../SECURITY_ASSESSMENT.md) for baseline findings, controls and limitations.

Passwords are stored as salted Argon2 hashes: a hash verifies a password without storing it in plaintext. JWT signing instead protects token integrity using a server secret; a signature is not encryption. The API requires a signed HS256 token with subject, issued-at and expiry claims, valid for 30 minutes. Each request looks up the active user and current role. Unknown users take a dummy password-verification path. No password or hash is returned by the profile API.

| Operation | Admin | Viewer | No valid token |
|---|---|---|---|
| Health, login, local API docs | Public | Public | Public |
| Devices, summary, probe, alerts, analytics, profile | Allowed | Allowed | 401 |
| Register device / update status | Allowed | 403 | 401 |

The probe is simulated and read-only. JWTs and profiles live only in React memory; refresh requires signing in again. Logout unmounts the dashboard and clears browser state; outstanding reads are aborted, and old unauthorized responses cannot log out a newer session. Viewer controls are hidden for usability, while FastAPI enforces access.

## Setup

Back up the existing `netpulse.db` before starting or seeding. Starting FastAPI uses `Base.metadata.create_all()` to add the `users` table if missing; it does not replace existing device or alert tables. Use an existing Python virtual environment:

```bash
source .venv/bin/activate                  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env                       # Windows: copy .env.example .env
```

Edit the ignored `.env` **locally**, not in chat or source control. Set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` to different strong passwords of 12 to 1024 characters. Optionally set a strong random `JWT_SECRET_KEY` of at least 32 characters. If unset, the application creates a random `.jwt-secret` with owner-only permissions locally; retain it across restarts. Never publish `.env`, `.jwt-secret`, database files, backups, passwords, hashes or tokens.

```bash
python -m scripts.seed_users
python -m scripts.seed_users              # second run skips existing users
python -m uvicorn app.main:app --reload --port 8001
```

Seeding creates active `admin` and `viewer` users only when those usernames do not already exist. It does not update, reactivate, or change passwords for existing users. Both passwords must be supplied even on a repeat run. The seed does not delete devices or alerts.

In a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the displayed Vite address (normally `http://127.0.0.1:5173`) and [API docs](http://127.0.0.1:8001/docs). The development proxy forwards `/auth`, `/devices`, `/alerts` and `/analytics` to port 8001. Cross-origin access is limited to `http://localhost:5173` and `http://127.0.0.1:5173`. Use the same backend port if running a different Vite port. For Swagger, obtain a token through login and use its Bearer authorization control without sharing the token.

## Verification and evidence

```bash
python -m pytest -q
git diff --check
npm --prefix frontend run build
```

- Baseline: 31 backend tests passed and the frontend built. Final validation: 46 tests passed with one existing Starlette/httpx deprecation warning, and the frontend built successfully. Counts may differ as tests evolve.
- The original local database had 20 devices and 6 alerts before this lab. A consistent SQLite backup was created before the schema change. After adding the users table, it still had 20 devices and 6 alerts, and 0 users; integrity check returned `ok`. Counts are learner-specific, not fixed targets.
- On a disposable SQLite database, seeding twice produced `inserted=2, skipped=0` and `inserted=0, skipped=2`. Automated tests cover missing, invalid, expired and tampered tokens, inactive/deleted users, viewer 403, admin writes, validation, CORS, response headers, uniqueness and seed idempotency.
- In the browser, disposable admin and viewer accounts were used to register and update a synthetic device, check read-only viewer controls, logout and refresh. Login and viewer layout were also checked at a 375px viewport. No learner device or alert was changed by these browser checks.
- Actual learner accounts are not seeded by the implementation: set passwords locally and run the seed commands above. Recheck both roles with your own local data; perform writes only in an isolated database.

![Login screen without credentials](screenshots/login.png)

![Admin dashboard with a synthetic device](screenshots/admin.png)

![Viewer read-only dashboard with a synthetic device](screenshots/viewer.png)

## Limitations

Local HTTP only; no MFA, refresh token, revocation, password reset or production rate limiting. HTTPS, deployment secret management, infrastructure logging review and further security testing are required before production. Existing signed tokens remain valid until expiry even after browser logout.
