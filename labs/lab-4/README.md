# Lab 4: Structured Logging & Request Tracing

## Purpose

This lab extends the SQLite-backed NetPulse API from Lab 3 with safe, searchable JSON application logs and one request ID shared by the HTTP request, route, service, and response. The objective is to let an IT support engineer follow a device status change and its offline alert without logging request bodies or secret values.

## Learning Outcomes

- Configure standard Python logging and structlog once for application loggers without replacing Uvicorn's handlers.
- Render application events as JSON with an event name, level, ISO timestamp, and useful safe fields.
- Validate or generate `X-Request-ID` at the HTTP boundary, bind it to structlog context, and return it to the caller.
- Correlate route and service events without passing request IDs through application function arguments.
- Record request outcome and elapsed time, safely log handled domain errors, and include traceback frames for unexpected failures without their raw exception messages.
- Add a last-resort redaction processor and test against an isolated SQLite database.

## Implementation

`app/logging_config.py` configures a named `app` logger tree at INFO level. Structlog merges context variables, adds the level and an ISO timestamp, masks top-level fields whose case-insensitive names are `password`, `token`, `api_key`, `authorization`, or `secret`, then renders one JSON object per application event. The standard logging bridge is scoped to application loggers; Uvicorn startup and access output remain plain text.

`app/main.py` validates supplied request IDs against 1–64 ASCII letters, numbers, underscores, or hyphens. Unsafe or absent IDs are replaced with `uuid.uuid4().hex`. Middleware clears and binds structlog context, adds the same ID to responses (including the handled 500 response), and emits one `request_completed` record with method, route template when available, status code, and elapsed milliseconds. It does not record query strings or bodies.

`app/routes/devices.py` emits `device_registration_requested`. `app/services/device_service.py` emits `device_registered`, `device_status_changed`, and `offline_alert_created`. The existing service rules remain unchanged: only an online-to-offline transition creates an alert. The 404 and 409 handlers each emit one WARNING with an error type and only a safe device ID. Unexpected failures emit one ERROR with the exception type and traceback frames, then are re-raised for FastAPI's server-error handling.

`tests/test_request_tracing.py` uses FastAPI `TestClient`, `httpx`, and a temporary SQLite file. It overrides the same `get_session` dependency used by the routes, preserves its commit/rollback behavior, and disables only the production database lifespan in the test fixture. It does not use or modify the persistent `netpulse.db`.

## Step-by-Step Approach

1. **Check the Lab 3 baseline.** Inspect the existing endpoints, service, repository protocol, SQLite session dependency, and online-to-offline alert rule. Confirm the test suite passes before adding logging. Do not create a new project or change the database or API contracts.
2. **Add Python logging.** Create `app/logging_config.py` and configure the application logger tree once at app initialization with INFO as its default. Add meaningful registration and missing-device events without recording request bodies, passwords, or tokens. The final implementation places the single missing-device WARNING in the domain exception handler so it is not duplicated.
3. **Render structured JSON.** Add structlog to `requirements.txt` and bridge structlog to standard Python logging with context merging, severity, ISO timestamps, and a final JSON renderer. Keep Uvicorn's own startup/access handlers untouched and avoid duplicate application handlers.
4. **Introduce request correlation.** At the start of each request, clear old context. Accept only a short safe `X-Request-ID`; otherwise generate a UUID hex value. Bind it before the endpoint runs, put it on the response, and clear the context in a `finally` block.
5. **Connect workflow events.** Log the registration request in the route and successful registration/status/alert events at the service workflow points. Do not create IDs in the route, service, or repository, and do not pass an ID as a function argument.
6. **Log completion and failures safely.** Measure elapsed time with `time.perf_counter()`. Use a route template when available, otherwise the path without its query string. Log one completion record for successful and handled-error responses. For 404 and 409, log one WARNING with `error_type` and a validated safe device ID. For an unexpected error, log its type and traceback frames, suppress the raw exception message, and re-raise it.
7. **Add a redaction safety net.** Mask exact top-level sensitive field names without regard to case. The test emits only a fake token and verifies it is absent from rendered output while a safe device ID remains intact. This is a last-resort guard, not permission to log bodies, personal data, or nested sensitive structures.
8. **Test with isolated data.** Add `httpx`, use `TestClient`, and override the same `get_session` callable used in production routes. Give each test a temporary database and clear dependency overrides on teardown. Check generated, supplied, and invalid IDs; JSON fields; correlation; errors; redaction; and the single-alert rule.
9. **Run and investigate the app.** Start Uvicorn, register a fresh device, change it from online to offline with a chosen request ID, inspect the matching route/service/completion events and response header, and repeat the PATCH to prove no second alert is stored. Update the documentation without deleting the persistent SQLite database.

## Files and Tools

- `app/logging_config.py` — One-time stdlib/structlog configuration, safe device-ID filtering, and redaction processors.
- `app/main.py` — Request-ID middleware, request completion/error logging, and the existing domain exception handlers.
- `app/routes/devices.py` — Registration-request event.
- `app/services/device_service.py` — Registration, status-change, and offline-alert events; existing alert logic is retained.
- `app/db/database.py` and `app/db/dependencies.py` — Existing SQLite session and transaction lifecycle; unchanged by this lab.
- `tests/test_request_tracing.py` — HTTP middleware, event, redaction, domain-error, unexpected-error, and alert tests.
- `requirements.txt` — Adds `structlog` and `httpx` while keeping FastAPI and SQLAlchemy requirements.
- `labs/lab-4/screenshots/lab-4-final-output.png` — Real screenshot captured from the running Swagger UI after the live workflow.
- FastAPI and Uvicorn serve the API; structlog and Python logging produce structured records; pytest and TestClient verify behavior; `curl` sends custom request-ID headers; Swagger UI supports normal API walkthroughs.

## Setup and Run

Requirements: Python 3.11 or newer and the project dependencies. From the repository root, create and activate a virtual environment, then install the requirements:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate with:

```powershell
.venv\Scripts\Activate.ps1
```

Run the tests and start the API from the repository root:

```bash
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs). The default SQLite file is `netpulse.db` in the current working directory; do not delete or reset it for this lab. The application uses synchronous SQLAlchemy sessions with FastAPI's sync-route/thread-pool behavior; the async probe remains simulated and does not change device state.

## Verify the Workflow

Use a fresh device ID. This run used `RTR-401`; if it already exists in your database, choose another unused ID consistently.

1. In `/docs`, use `POST /devices` to register:

```json
{
  "device_id": "RTR-401",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.41",
  "status": "online"
}
```

Expect HTTP 201. For custom headers, use a terminal. Bash example:

```bash
curl -i -X PATCH "http://127.0.0.1:8000/devices/RTR-401/status" \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-trace-401" \
  -d '{"status":"offline"}'
```

PowerShell equivalent:

```powershell
$r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/devices/RTR-401/status" -Method Patch -Headers @{"X-Request-ID"="lab-trace-401"} -ContentType "application/json" -Body '{"status":"offline"}'; $r.Headers["X-Request-ID"]
```

2. Confirm HTTP 200, status `offline`, and response header `X-Request-ID: lab-trace-401`. Repeat the PATCH and confirm the alert count does not increase.
3. Use `GET /alerts` to find exactly one alert for `RTR-401`. `GET /devices/summary` and `GET /devices/RTR-401/probe` should continue to work; the probe reports a simulated reachable result and does not modify the device.
4. Search the application JSON output for `lab-trace-401`. `device_status_changed`, `offline_alert_created`, and `request_completed` must share that `request_id`. Registration request and registration-complete events likewise share their request ID.
5. Send an unknown device request with a safe ID. Expect the existing 404 JSON body, one WARNING with `error_type` and safe `device_id`, a `request_completed` event with status 404, and the same response request ID. Duplicate registration retains HTTP 409; invalid request data retains HTTP 422.
6. In the redaction test, verify that `DEMO-DO-NOT-USE` never appears in rendered log output and `RTR-TEST` remains present.

The live walkthrough in this workspace returned 201 for registration and 200 for both offline PATCH requests. The second PATCH created no additional alert. `GET /alerts` showed one new `RTR-401` alert, the summary reported 3 total devices (1 online, 2 offline), and the probe remained successful. The two pre-existing devices and the existing `RTR-101` alert were preserved.

### Test and Example Commands

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m examples.async_probe_demo
python -m examples.sqlite_crud_demo
python -m uvicorn app.main:app --reload
```

The verified test result was **21 passed**. The async probe demo returned three simulated reachable results for each strategy; concurrent waiting was shorter in this run. The CRUD demo used a temporary database and printed Create, Read, Update, and Delete results. In this Linux workspace, commands were run through `.venv/bin/python` because a system `python` alias was unavailable.

## Output Screenshot

![Live Swagger response showing the persisted alerts and response request ID](screenshots/lab-4-final-output.png)

*Swagger UI's live `GET /alerts` response shows the preserved `RTR-101` alert and the single new `RTR-401` offline alert, together with the response's `X-Request-ID` header.*

## Logging and Runtime Notes

- `request_id` identifies one HTTP request; `device_id` identifies the device being acted on. The request ID is bound once at the HTTP boundary and automatically merged into application events.
- INFO records describe successful workflow and completion events. WARNING records describe handled 404/409 domain errors. ERROR records identify unexpected failures and include traceback frames without raw exception messages.
- The redaction processor masks only exact top-level sensitive key names (case-insensitive). It does not inspect request bodies or recursively protect nested fields; developers must not log bodies, personal data, credentials, or nested sensitive structures.
- FastAPI is an ASGI application served by Uvicorn. SQLAlchemy sessions are synchronous; sync endpoints and dependencies run through FastAPI's thread-pool behavior. This lab does not add OpenTelemetry, cloud monitoring, a new database, or public endpoints.

## Completion Result

Lab 4 adds machine-readable application events and end-to-end request correlation while retaining Lab 3's persistent SQLite storage, repository protocol, request-scoped commit/rollback boundary, endpoint schemas, and alert transition rule. The complete test suite passes, and the live run confirms the response header, persisted alert, no duplicate on a repeated offline update, and continued summary/probe behavior.