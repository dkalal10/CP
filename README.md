# NetPulse

NetPulse is a learning API for registering network devices, tracking status changes, and recording offline alerts. It is a local SQLite application, not a production monitoring platform.

## Lab Index

1. **Lab 1: NetPulse Monitoring Architecture** — Establishes the FastAPI endpoints, layered design, in-memory repository, and offline-transition alert rule. **Status: Completed.** [Detailed Lab 1 documentation](LABS_1_TO_3.md#lab-1-netpulse-monitoring-architecture)
2. **Lab 2: Python Backend Fundamentals** — Adds the repository protocol, device summary and simulated probe endpoints, and centralized domain-error handling. **Status: Completed.** [Detailed Lab 2 documentation](LABS_1_TO_3.md#lab-2-python-backend-fundamentals)
3. **Lab 3: Database Integration and Python Runtime** — Replaces active in-memory storage with SQLite persistence while preserving the API and transaction boundary. **Status: Completed.** [Detailed Lab 3 documentation](LABS_1_TO_3.md#lab-3-database-integration-and-python-runtime)
4. **Lab 4: Structured Logging & Request Tracing** — Adds safe JSON application events, one validated request ID per HTTP request, request completion logging, and focused isolated tests. **Status: Completed.** [Detailed Lab 4 documentation](labs/lab-4/README.md)
5. **Lab 5: Advanced FastAPI & React Dashboard** — Adds filterable and paginated device listing, a repeatable SQLite demo seed, and a React inventory dashboard backed by FastAPI. **Status: Completed.** [Detailed Lab 5 documentation](labs/lab-5/README.md)
6. **Lab 6: React Device Management** — Adds device registration and backend-powered search and filters to the existing dashboard. **Status: Completed.** [Detailed Lab 6 documentation](labs/lab-6/README.md)
7. **Lab 7: Advanced SQLite Analytics** — Adds SQL-backed device and alert analytics, a dashboard, and a reversible demo alert seed. **Status: Completed.** [Detailed Lab 7 documentation](labs/lab-7/README.md)

Detailed instructions, implementation notes, commands, verification steps, and output screenshots are available in the linked lab README files. Labs 1–3 remain together in the preserved root-level document; current and future labs have their own documentation.

## Repository Structure

- `app/` — FastAPI application, device routes and service, repositories, and SQLite setup.
- `tests/` — Isolated service, repository, transaction, and request-tracing tests.
- `examples/` — Async probe and disposable SQLite CRUD demonstrations.
- `LABS_1_TO_3.md` — Existing detailed documentation and outputs for Labs 1–3.
- `labs/lab-4/` — Lab 4 documentation and its captured Swagger output.
- `labs/lab-5/` — Lab 5 documentation and its captured React dashboard output.
- `labs/lab-6/` — Lab 6 documentation and its captured dashboard output.
- `labs/lab-7/` — Lab 7 analytics documentation and dashboard evidence.

Lab 1 established the working API and the in-memory baseline that Lab 2 extends. The following sections describe that historical baseline; Lab 2 changes error mapping, and Lab 3 replaces the active storage. To reproduce the original in-memory behavior, use the corresponding earlier Git revision, not the current Lab 3 checkout.

### Learning Objectives

- Define REST endpoints with FastAPI.
- Validate request data with Pydantic, including IPv4 addresses.
- Separate HTTP, business logic, and storage responsibilities in layers.
- Understand a simple in-memory repository.
- Implement status-transition business rules in a service.
- Use an event hook to create an alert.
- Keep pytest tests isolated with fresh state for each test.

### Lab 1 Project Structure

```text
NetPulse/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── events.py
│   ├── routes/
│   │   ├── __init__.py
│   │   └── devices.py
│   ├── services/
│   │   ├── __init__.py
│   │   └── device_service.py
│   └── repositories/
│       ├── __init__.py
│       └── device_repository.py
├── tests/
│   ├── __init__.py
│   └── test_device_service.py
├── requirements.txt
├── README.md
└── .gitignore
```

- `app/main.py` creates the FastAPI application, includes routes, and defines health.
- `app/models.py` defines validated request and response data shapes.
- `app/routes/devices.py` accepts HTTP input and calls the service. In Lab 1 it also mapped service errors; Lab 2 moves that mapping to `app/main.py`.
- `app/services/device_service.py` applies registration and status-transition rules.
- `app/repositories/device_repository.py` owns in-memory device and alert collections.
- `app/events.py` creates and saves an alert after the service detects an offline transition.
- `tests/test_device_service.py` tests business behavior with the real service, repository, and event function.
- `requirements.txt` lists the small set of runtime and test dependencies.
- `.gitignore` excludes virtual environment, Python cache, and common editor temporary files.

### Architecture Overview

Each layer has one job. Routes understand HTTP; the service understands business rules; the repository understands storage; models define the data contract; and the event function creates the alert side effect. Service errors are ordinary Python exceptions, not `HTTPException`, so the service does not depend on FastAPI. Lab 1 translated those errors in the routes; Lab 2 centralizes that translation in the application.

```text
HTTP request
    ↓
FastAPI route
    ↓
DeviceService
    ↓
InMemoryDeviceRepository

Online → offline transition
    ↓
create_offline_alert()
    ↓
repository.save_alert()
```

In Lab 1, the route module created one shared in-memory repository and service. Lab 3 instead constructs a database-backed repository and service per request.

### Why This Is a Modular Monolith

NetPulse is one application that runs and deploys as a single process. Its route, service, repository, model, and event code is separated into internal modules, but those modules are not separate network services. This keeps the learning example easy to run while making responsibilities visible.

### Setup

Create and activate a virtual environment from the project root:

```bash
python -m venv .venv
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies and start the API:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The server listens at `http://127.0.0.1:8000` by default.

### Lab 1 API Endpoints

| Method | Path | Purpose | Success | Important error |
| --- | --- | --- | --- | --- |
| POST | `/devices` | Register a device | 201 | 409 for a duplicate ID; 422 for invalid input |
| GET | `/devices` | List registered devices | 200 | — |
| GET | `/devices/{device_id}` | Retrieve one device | 200 | 404 if missing |
| PATCH | `/devices/{device_id}/status` | Change a device status | 200 | 404 if missing; 422 for invalid status |
| GET | `/alerts` | List recorded alerts | 200 | — |
| GET | `/health` | Check that the API responds | 200 | — |

### Validation Rules

Device types are limited to `router`, `switch`, and `server`. Status values are limited to `online` and `offline`; a new device defaults to `online`. The device ID and name must be non-empty strings. `ip_address` must parse as IPv4; IPv6 and invalid address strings are rejected. The standard library's `ipaddress` module parses and normalizes accepted addresses.

FastAPI validates request bodies against the Pydantic models before calling an endpoint. Invalid fields or values produce HTTP 422 with validation details, rather than entering the service layer.

### Lab 1 Output

![LAB1 Output](LAB1_output.png)

### Swagger Walkthrough

1. Start the server and open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
2. Expand `POST /devices`, select **Try it out**, and submit:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect HTTP 201 and the registered device response.

3. Use `PATCH /devices/RTR-101/status` with:

```json
{
  "status": "offline"
}
```

Expect HTTP 200 and a device response whose status is `offline`.

4. Run `GET /alerts`. Expect exactly one alert for `RTR-101`, with a message describing the online-to-offline transition.
5. Repeat the same offline PATCH, then run `GET /alerts` again. The alert count remains one because the service only creates an alert when the previous state was online and the requested state is offline; an already-offline device did not transition.
6. Submit the same registration again. Expect HTTP 409 because `RTR-101` is already registered.

### In-Memory State

In Labs 1 and 2, the repository was shared by requests handled by the process, and restarting cleared all state. In the current Lab 3 implementation, data is stored in SQLite and survives a restart.

### Automated Testing

Run the service tests from the project root:

```bash
python -m pytest -q
```

Pytest creates a fresh `InMemoryDeviceRepository` and a `DeviceService` for every test via a function-scoped fixture. That isolation prevents a device or alert from one test from changing another test's result. The tests use the actual repository, service, and event implementation without requiring an HTTP test client.

### OpenAPI and Swagger

FastAPI combines route definitions, response metadata, and Pydantic request/response models to generate an OpenAPI schema at `/openapi.json`. Swagger UI at `/docs` reads that schema to display endpoints, models, examples, and documented error responses.

### Error Behavior

- HTTP 404 means a requested device ID does not exist.
- HTTP 409 means a registration attempted to reuse an existing device ID.
- HTTP 422 means request data failed Pydantic validation, such as an unsupported status or an invalid/IPv6 address.

The service raises `DeviceNotFoundError` and `DeviceAlreadyExistsError`, not HTTP errors. Lab 1 translated them in the routes; Lab 2 handles them centrally in `app/main.py`.

### Replacing the Repository Later

Lab 2 expresses the repository operations (`add_device`, `list_devices`, `get_device`, `update_status`, `save_alert`, and `list_alerts`) as a protocol. Lab 3 supplies a database-backed implementation of those same operations.

### Troubleshooting

- **Import errors:** Run commands from the project root so Python can import the `app` package.
- **No tests discovered or imports fail during pytest:** Run `python -m pytest -q` from the project root, not from inside `tests/`.
- **Package import issues:** Confirm the `__init__.py` files are present in `app/`, `routes/`, `services/`, `repositories/`, and `tests/`.
- **Unexpected missing packages:** Activate the intended virtual environment, then run `python -m pip install -r requirements.txt` using that environment's Python.
- **Port already in use:** Stop the existing Uvicorn process, or start this server on another port with `python -m uvicorn app.main:app --reload --port 8001`.
- **HTTP 422:** Check exact field names and allowed values. Device type must be `router`, `switch`, or `server`; status must be `online` or `offline`; the address must be IPv4.
- **Device already present:** Use a different ID. In Lab 3, restarting Uvicorn does not remove stored devices.

### Limitations

- Labs 1 and 2 had no persistence; Lab 3 adds SQLite storage.
- No authentication or authorization.
- No real network monitoring or device pings.
- No concurrency guarantees for simultaneous updates.
- Intended only for learning and local demonstrations, not production operations.

## Lab 2: Python Backend Fundamentals

Lab 2 continues the existing Lab 1 modular monolith and its shared in-memory repository. It adds a structural repository contract, collection-based summaries, centralized domain-error handling, and a deterministic asynchronous probe without changing the original six endpoints. Its original implementation has no database; Lab 3 adds one.

### Learning and Result

- Use `typing.Protocol` and composition to separate the service and event hook from the concrete repository.
- Use a list, a dictionary, and a set to count devices and produce sorted unique types.
- Keep business exceptions in the service and translate them with FastAPI exception handlers; leave request validation to Pydantic.
- Use `asyncio.sleep`, `asyncio.gather`, and `time.perf_counter` to compare sequential and concurrent simulated I/O waits.
- Test with pytest and isolated in-memory repositories, without SQLite, an HTTP test client, or external network calls.

The result is the Lab 1 API plus `GET /devices/summary` and `GET /devices/{device_id}/probe`. The probe waits 0.2 seconds and always reports `reachable: true` and `simulated: true` for a registered device; it does not contact a device, modify status, or create alerts.

### Files and Tools

- `app/repositories/contracts.py`: `DeviceRepository` protocol for the existing six repository operations; `InMemoryDeviceRepository` satisfies it structurally.
- `app/services/device_service.py`: domain rules and `get_device_summary()`, which reads through `list_devices()`.
- `app/events.py`: alert hook accepting the repository contract.
- `app/models.py`: `DeviceSummary` response model alongside the existing validated models.
- `app/routes/devices.py`: the static summary route before the device-ID route, and the async probe route. Lab 2 used a shared in-memory service; Lab 3 injects a database-backed service.
- `app/main.py`: centralized 409 and 404 handlers and the existing health endpoint.
- `app/services/probe.py`: shared simulated probe; `examples/async_probe_demo.py` imports it, and `examples/__init__.py` makes the example runnable as a module.
- `tests/test_device_service.py`: existing isolated service tests plus summary and probe tests.
- `requirements.txt`: FastAPI, Uvicorn, Pydantic, and pytest; Lab 3 adds SQLAlchemy. The labs use Python 3.11+, VS Code, Git, and GitHub Copilot Chat in Agent mode.

### Step-by-Step Approach

1. **Preserve the baseline.** Open the completed Lab 1 project, inspect its six endpoints, repository methods, and online-to-offline alert rule. Check `git status`, run `python -m pytest -q`, and check `GET /health`. If Git has not been initialized, initialize it and commit the working Lab 1 project before starting; do not generate a new application.
2. **Add the repository contract.** Define `DeviceRepository` in `app/repositories/contracts.py` using the existing methods and signatures, and type the service and alert hook against it. Keep the dictionary/list storage, repository behavior, and single shared instance.
3. **Summarize devices.** Read `repository.list_devices()` in the service, count total, online, and offline devices, and sort unique device types. Expose the result through a response model at `GET /devices/summary`, registered before `GET /devices/{device_id}`.
4. **Centralize errors.** Handle `DeviceAlreadyExistsError` and `DeviceNotFoundError` in `app/main.py`, returning JSON `detail` messages with HTTP 409 and 404 respectively. Remove route-level duplication; invalid request data remains HTTP 422.
5. **Simulate an async check.** Add `simulate_device_probe()` using `await asyncio.sleep(0.2)`. The probe endpoint first checks that the device exists via the shared service, then awaits the function. Unknown IDs return 404, and successful checks leave stored state unchanged.
6. **Compare waiting strategies.** Run the example module from the project root. It uses three sample IDs and the same probe function, first sequentially and then concurrently with `asyncio.gather`, printing both result lists and elapsed times.
7. **Test in isolation.** Run the tests with fresh repositories. They cover empty and populated summaries, sorted unique types, duplicate and missing-device exceptions, and the simulated probe, in addition to the Lab 1 behavior.
8. **Verify and save progress.** Exercise the original endpoints, summary, errors, probe, and repeated offline update in Swagger. Restart the server to confirm the repository resets, record the result, and commit the Lab 2 changes on the lab branch.

### Run and Verify

Use the setup above from the project root, activate the virtual environment, and run:

```bash
python -m pytest -q
python -m examples.async_probe_demo
python -m uvicorn app.main:app --reload
```

The test suite should pass. The example prints three simulated results for each strategy; concurrent waiting is normally shorter, but actual timings vary. Open [Swagger UI](http://127.0.0.1:8000/docs) and use **Try it out** for the following walkthrough:

1. Check `GET /health` and register the two online devices with `POST /devices`:

```json
{
    "device_id": "RTR-101",
    "name": "Branch Router",
    "device_type": "router",
    "ip_address": "192.168.10.1",
    "status": "online"
}
```

```json
{
    "device_id": "SW-102",
    "name": "Floor Switch",
    "device_type": "switch",
    "ip_address": "192.168.10.2",
    "status": "online"
}
```

2. Use `GET /devices` and `GET /devices/RTR-101` to retrieve the records. `GET /devices/summary` reports `total_devices: 2`, `online_count: 2`, `offline_count: 0`, and `device_types: ["router", "switch"]`.
3. Submit `{"status": "offline"}` to `PATCH /devices/RTR-101/status`. The summary now reports one online and one offline device. `GET /alerts` contains one alert; repeat the same PATCH and confirm it still contains exactly one.
4. Call `GET /devices/RTR-101/probe`. The response contains `device_id`, `reachable: true`, and `simulated: true`. Check that the device is still offline and the alert count is still one.
5. Register `RTR-101` again for HTTP 409, request an unknown ID or its probe for HTTP 404, and submit an invalid status for HTTP 422.
6. In the Lab 2 revision, stop and restart Uvicorn: `GET /devices` and `GET /alerts` return empty lists. In Lab 3, the same records persist instead.

### Lab 2 Output

Swagger UI showing the new summary and probe endpoints:

![Lab 2 Swagger endpoints](LAB2_output.png)

For submission, capture Swagger results for the two devices, the single offline alert and the probe, as well as the example and pytest terminal output. Record the commit ID with `git log -1 --oneline`.

### Lab 2 Troubleshooting

- If `/devices/summary` returns 404, check that its static route precedes the device-ID route and restart Uvicorn.
- If the example cannot import `app`, run it from the project root and check `examples/__init__.py` exists.
- If a registered device's probe returns 404, check that registration and probe use the same shared repository and that the server has not restarted.
- Restarting Uvicorn clears devices and alerts in the Lab 2 revision only. Lab 3 introduces SQLAlchemy and SQLite without migrations.

## Lab 3: Database Integration and Python Runtime

Lab 3 builds on the Lab 2 repository protocol and service rules, replacing the active in-memory store with local SQLite persistence. The original eight endpoints, Pydantic models, centralized 409/404 handlers, 422 validation, summary, and simulated probe remain in place. No cloud database, migrations, authentication, logging middleware, or public DELETE endpoint is added.

### Learning and Result

- Use SQLAlchemy 2.x declarative models, an engine, and sessions with SQLite.
- Replace storage behind the existing `DeviceRepository` without moving business logic into routes or SQLAlchemy.
- Commit once per successful request and roll back on failure, so an offline status update and its alert are saved together or not at all.
- Demonstrate Create, Read, Update, and Delete (CRUD) without deleting application data.
- Isolate database tests using temporary SQLite files and verify data persists across application restarts.
- Understand how FastAPI, Uvicorn, ASGI, and synchronous database operations interact.

The API creates `netpulse.db` in the current working directory at startup. When started from the project root, the file is in that root and is ignored by Git. Devices and alerts survive server restarts; the probe remains a simulated, non-mutating check. This learning implementation does not guarantee concurrent updates cannot race.

### Files and Tools

- `app/db/database.py`: declarative base, SQLite engine, session factory, and `get_session()` transaction dependency; `check_same_thread=False` supports the sync FastAPI routes.
- `app/db/models.py`: `DeviceRow` and `AlertRow` database tables, separate from the public Pydantic models.
- `app/db/dependencies.py`: constructs a `DeviceService` with one SQLAlchemy repository and function-scoped session per request.
- `app/repositories/sqlalchemy_device_repository.py`: the six existing repository methods, converting database rows to the same Pydantic objects. The in-memory implementation remains available for Lab 2 tests.
- `app/main.py`: imports the ORM models and creates tables at application startup; exception handlers remain unchanged.
- `app/routes/devices.py`: injects the service and performs the probe's device lookup through a synchronous dependency.
- `tests/test_sqlalchemy_repository.py`: temporary-file persistence, domain behavior, rollback, and commit-failure tests; `tests/test_device_service.py` retains the in-memory and async probe tests.
- `examples/sqlite_crud_demo.py`: a standalone CRUD demonstration using a disposable database.
- `requirements.txt`: `fastapi>=0.121` and `SQLAlchemy>=2,<3`, plus Uvicorn, Pydantic, and pytest. `.gitignore` excludes `netpulse.db` and Python caches.

### Step-by-Step Approach

1. **Preserve Lab 2.** Check Git status and the existing baseline commit, review the six repository methods and the online-to-offline-only alert rule, and run `python -m pytest -q`. Create a Lab 3 branch from the completed project.
2. **Install dependencies.** Activate the project environment and run `python -m pip install -r requirements.txt`; use `python -m pip show SQLAlchemy` to check the installed version. FastAPI 0.121 or newer supports the function-scoped yield dependency.
3. **Create the database.** Define the SQLite engine, session factory, declarative base, device and alert rows, and startup table creation. `get_session()` commits on success, rolls back on an exception, and always closes the session; `netpulse.db` is not committed.
4. **Implement and inject storage.** Implement the existing protocol with SQLAlchemy `select()`, `session.add()`, and row attribute updates. Inject the repository and service through the request-scoped session; do not commit inside repository methods, the service, or routes.
5. **Verify atomicity.** The status change and offline alert use the same session and transaction. The rollback test flushes both changes, raises an injected exception, and confirms a separate session sees neither. A request-level test also checks that a failed commit does not return success.
6. **Demonstrate CRUD and persistence.** Use the API for create, read, and update; run the standalone temporary-database example for delete. Restart Uvicorn without deleting the database and verify the devices, alerts, and summary remain; verify the probe changes none of them.
7. **Run isolated tests.** Each SQLite test creates its own temporary database and disposes its engine. Run the entire suite and compare the live `/devices` and `/alerts` results before and after pytest.
8. **Run the ASGI app and save progress.** Open `/docs`, complete the walkthrough, check Git ignores the database and caches, and commit the Lab 3 work. Keep `netpulse.db` out of the submission.

### Python Runtime

Uvicorn is the ASGI server; FastAPI is the ASGI application it serves. ASGI supports asynchronous endpoints such as the simulated probe, while the older WSGI interface is synchronous. SQLAlchemy here uses synchronous sessions: normal `def` routes and the probe's synchronous lookup dependency run in FastAPI's thread pool, so the lookup is not performed directly on the async event loop. The async probe then waits without changing database state.

### Run and Verify

From the project root, activate the virtual environment and run:

```bash
python -m pip install -r requirements.txt
python -m pip show SQLAlchemy
python -m pytest -q
python -m examples.async_probe_demo
python -m examples.sqlite_crud_demo
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and check `GET /health`. For the exact counts below, use an empty lab database; otherwise use fresh device IDs and adjust the counts. Only remove an existing `netpulse.db` after stopping Uvicorn and confirming it contains disposable data.

1. Submit the `RTR-101` router and `SW-102` switch JSON from the Lab 2 walkthrough to `POST /devices`. Both begin online and return HTTP 201.
2. Check `GET /devices`, `GET /devices/RTR-101`, and `GET /devices/summary`. With an empty starting database, the summary reports two devices, two online, zero offline, and types `["router", "switch"]`.
3. PATCH `RTR-101` with `{"status": "offline"}`. `GET /alerts` shows one new alert; repeat the PATCH and confirm it is still one. The summary now reports one online and one offline.
4. Call `GET /devices/RTR-101/probe`; it reports `reachable: true` and `simulated: true`. Verify the stored device remains offline and the alert list is unchanged. Check duplicate registration returns 409, unknown devices return 404, and invalid status returns 422.
5. Stop and restart Uvicorn without deleting `netpulse.db`. The devices and alert remain available. Run `python -m pytest -q` and compare the results again: tests use temporary files, not the live database.
6. Run `python -m examples.sqlite_crud_demo`: it prints Create, Read, Update, and Delete operations on a temporary database. The API has no DELETE route.

### Lab 3 Output

Swagger endpoints:

![Lab 3 Swagger endpoints](LAB3_output.png)

These responses were captured after restarting Uvicorn: [persisted devices](LAB3_devices.png), [device summary](LAB3_summary.png), and [one offline alert](LAB3_alert.png).

For submission, also capture the passing pytest terminal output and the commit shown by `git log -1 --oneline`; do not submit the database file. Check ignore rules with `git check-ignore -v netpulse.db app/__pycache__/main.cpython-312.py` (the cache filename depends on the Python version).

### Lab 3 Troubleshooting

- **Missing SQLAlchemy:** Activate the project environment and run `python -m pip install "SQLAlchemy>=2,<3"`.
- **No such table:** Ensure ORM models are imported before startup table creation and that the application and tests use the intended SQLite files.
- **SQLite thread error:** Check `check_same_thread=False` and the per-request session wiring.
- **Missing data after restart:** Run from the same project directory; the relative SQLite URL points to `netpulse.db` in the current working directory.
- **Duplicate alert or partial update:** Verify status and alert share one session and that only `get_session()` commits or rolls back.
- **Tests affect live data:** Check test dependency overrides and temporary database fixtures; never point tests at `netpulse.db`.

Hands-on 4 introduces structured logging and request tracing; those features are not part of this lab.
