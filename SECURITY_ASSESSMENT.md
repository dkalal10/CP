# NetPulse security assessment

This assessment covers the FastAPI/React application, not the independent Lab 8 Django project. The pre-change baseline was 31 passing backend tests and a successful frontend build.

| Area | Baseline assessment | Current control and remaining review |
|---|---|---|
| Authentication | **Confirmed gap:** device and analytics routes had no login. | Argon2 password verification, generic failures and 30-minute signed JWTs; public health, login and local docs. No rate limiting or MFA. |
| Authorization | **Confirmed gap:** writes and reads had no role checks. | Active user and current role are reloaded from SQLite on every request. Both roles can read; only admin can register or change status. React controls are not the security boundary. |
| Validation | **Requires review:** Pydantic validated types and IPv4, but whitespace-only device IDs/names were accepted. | Device text is trimmed and bounded; invalid inputs return 422 without echoing submitted values. Continue reviewing future fields and operational limits. |
| SQL queries | **Already protected for reviewed routes:** SQLAlchemy builds parameterized queries. | Retain parameterization when adding queries; no claim is made about unreviewed external code. |
| XSS | **Already protected for reviewed dashboard:** React renders values as text, without unsafe HTML. | Continue avoiding raw HTML and review third-party components. |
| Error handling | **Already protected in reviewed handlers:** generic server failures and domain errors avoid exception messages. | Login failures are generic, and validation responses exclude input values. Review new handlers and deployment proxy logs. |
| Secrets | **Requires review:** no authentication secret existed at baseline. | Environment key or generated, ignored local key; ignored `.env`; example contains no credentials. Production requires HTTPS and managed secrets. |
| Logging | **Already protected in reviewed application events:** sensitive fields and exception messages are redacted; bodies are not logged. | Avoid placing secrets in URLs: web servers and unrecognized request paths can be logged. Review infrastructure logging separately. |
| CORS | **Requires review:** no cross-origin policy was configured. | Explicit localhost and 127.0.0.1 port 5173 origins, GET/POST/PATCH and required headers. Restrict or configure deployment origins separately. |

Security headers include `nosniff`, `DENY` and `strict-origin-when-cross-origin`; authentication responses are marked `no-store`. The simulated probe does not mutate data. Tests cover token tampering and expiration, deleted/inactive users, roles, CORS, validation and response redaction. These are local development controls, not a penetration test.

Known limitations: local HTTP; no MFA, refresh tokens, token revocation, password reset or production rate limiting. Logout clears browser memory but does not revoke a previously issued token. The signing key must be shared consistently by workers and protected; rotating it invalidates issued tokens. Local docs are intentionally public. There is no automatic password rotation or update of existing seeded accounts. Manual production security, deployment, accessibility and infrastructure reviews remain necessary.
