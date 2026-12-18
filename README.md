# NetPulse – Network Monitoring Architecture

## Project Overview

NetPulse is a small API for an IT operations team to register routers, switches, and servers, inspect their status, and review alerts when a device changes from online to offline. Device records and alerts are held only in Python memory while the application process is running.

This learning project does not ping real devices, make external network calls, or monitor a real network. It is not a production monitoring platform.

## Lab 1: NetPulse Monitoring Architecture

Lab 1 established the working API and the in-memory baseline that Lab 2 extends. The following sections describe that baseline; Lab 2 changes the error mapping and adds the files and endpoints documented below.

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

The route module creates one shared repository and one service that uses it. Recreating the repository in every endpoint call would make each request see an empty store and lose state between requests.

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
6. Submit the same registration again. Expect HTTP 409 because `RTR-101` is already registered in this running process.

### In-Memory State

The repository is shared by requests handled by the process, so registered devices and alerts remain available during that run. Nothing is written to disk or a database. Restarting the process clears all state; stop the server with Ctrl+C and start it again with the Uvicorn command above for a clean demonstration.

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

A future database-backed repository could implement the same operations (`add_device`, `list_devices`, `get_device`, `update_status`, `save_alert`, and `list_alerts`). Lab 2 expresses these operations as a protocol, keeping business rules separate from storage details. This project intentionally does not include a database repository or database dependencies.

### Troubleshooting

- **Import errors:** Run commands from the project root so Python can import the `app` package.
- **No tests discovered or imports fail during pytest:** Run `python -m pytest -q` from the project root, not from inside `tests/`.
- **Package import issues:** Confirm the `__init__.py` files are present in `app/`, `routes/`, `services/`, `repositories/`, and `tests/`.
- **Unexpected missing packages:** Activate the intended virtual environment, then run `python -m pip install -r requirements.txt` using that environment's Python.
- **Port already in use:** Stop the existing Uvicorn process, or start this server on another port with `python -m uvicorn app.main:app --reload --port 8001`.
- **HTTP 422:** Check exact field names and allowed values. Device type must be `router`, `switch`, or `server`; status must be `online` or `offline`; the address must be IPv4.
- **Device already present:** State remains in the current process. Use a different ID or restart Uvicorn to begin with empty in-memory storage.

### Limitations

- No persistence: process restart clears devices and alerts.
- No authentication or authorization.
- No real network monitoring or device pings.
- No concurrency guarantees for simultaneous updates.
- Intended only for learning and local demonstrations, not production operations.

## Lab 2: Python Backend Fundamentals

Lab 2 continues the existing Lab 1 modular monolith and its shared in-memory repository. It adds a structural repository contract, collection-based summaries, centralized domain-error handling, and a deterministic asynchronous probe without changing the original six endpoints or adding a database.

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
- `app/routes/devices.py`: shared repository and service, the static summary route before the device-ID route, and the async probe route.
- `app/main.py`: centralized 409 and 404 handlers and the existing health endpoint.
- `app/services/probe.py`: shared simulated probe; `examples/async_probe_demo.py` imports it, and `examples/__init__.py` makes the example runnable as a module.
- `tests/test_device_service.py`: existing isolated service tests plus summary and probe tests.
- `requirements.txt`: FastAPI, Uvicorn, Pydantic, and pytest. The lab uses Python 3.11+, VS Code, Git, and GitHub Copilot Chat in Agent mode.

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
6. Stop and restart Uvicorn. `GET /devices` and `GET /alerts` return empty lists because data exists only in the process's memory.

### Lab 2 Output

Swagger UI showing the new summary and probe endpoints:

![Lab 2 Swagger endpoints](LAB2_output.png)

For submission, capture Swagger results for the two devices, the single offline alert and the probe, as well as the example and pytest terminal output. Record the commit ID with `git log -1 --oneline`.

### Lab 2 Troubleshooting

- If `/devices/summary` returns 404, check that its static route precedes the device-ID route and restart Uvicorn.
- If the example cannot import `app`, run it from the project root and check `examples/__init__.py` exists.
- If a registered device's probe returns 404, check that registration and probe use the same shared repository and that the server has not restarted.
- Restarting Uvicorn intentionally clears devices and alerts. There is no SQL, SQLite, ORM, migration, or persistence in this lab; the next capstone introduces SQLAlchemy and SQLite.