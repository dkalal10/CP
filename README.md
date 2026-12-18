# NetPulse – Network Monitoring Architecture

## Project Overview

NetPulse is a small API for an IT operations team to register routers, switches, and servers, inspect their status, and review alerts when a device changes from online to offline. Device records and alerts are held only in Python memory while the application process is running.

This learning project does not ping real devices, make external network calls, or monitor a real network. It is not a production monitoring platform.

## Learning Objectives

- Define REST endpoints with FastAPI.
- Validate request data with Pydantic, including IPv4 addresses.
- Separate HTTP, business logic, and storage responsibilities in layers.
- Understand a simple in-memory repository.
- Implement status-transition business rules in a service.
- Use an event hook to create an alert.
- Keep pytest tests isolated with fresh state for each test.

## Project Structure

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
- `app/routes/devices.py` accepts HTTP input, calls the service, and maps service errors to HTTP errors.
- `app/services/device_service.py` applies registration and status-transition rules.
- `app/repositories/device_repository.py` owns in-memory device and alert collections.
- `app/events.py` creates and saves an alert after the service detects an offline transition.
- `tests/test_device_service.py` tests business behavior with the real service, repository, and event function.
- `requirements.txt` lists the small set of runtime and test dependencies.
- `.gitignore` excludes virtual environment, Python cache, and common editor temporary files.

## Architecture Overview

Each layer has one job. Routes understand HTTP; the service understands business rules; the repository understands storage; models define the data contract; and the event function creates the alert side effect. Service errors are ordinary Python exceptions, not `HTTPException`, so the service does not depend on FastAPI. Only routes translate those errors into HTTP responses.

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

## Why This Is a Modular Monolith

NetPulse is one application that runs and deploys as a single process. Its route, service, repository, model, and event code is separated into internal modules, but those modules are not separate network services. This keeps the learning example easy to run while making responsibilities visible.

## Setup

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

## API Endpoints

| Method | Path | Purpose | Success | Important error |
| --- | --- | --- | --- | --- |
| POST | `/devices` | Register a device | 201 | 409 for a duplicate ID; 422 for invalid input |
| GET | `/devices` | List registered devices | 200 | — |
| GET | `/devices/{device_id}` | Retrieve one device | 200 | 404 if missing |
| PATCH | `/devices/{device_id}/status` | Change a device status | 200 | 404 if missing; 422 for invalid status |
| GET | `/alerts` | List recorded alerts | 200 | — |
| GET | `/health` | Check that the API responds | 200 | — |

## Validation Rules

Device types are limited to `router`, `switch`, and `server`. Status values are limited to `online` and `offline`; a new device defaults to `online`. The device ID and name must be non-empty strings. `ip_address` must parse as IPv4; IPv6 and invalid address strings are rejected. The standard library's `ipaddress` module parses and normalizes accepted addresses.

FastAPI validates request bodies against the Pydantic models before calling an endpoint. Invalid fields or values produce HTTP 422 with validation details, rather than entering the service layer.

## LAB1 Output

![LAB1 Output](LAB1_output.png)

## Swagger Walkthrough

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

## In-Memory State

The repository is shared by requests handled by the process, so registered devices and alerts remain available during that run. Nothing is written to disk or a database. Restarting the process clears all state; stop the server with Ctrl+C and start it again with the Uvicorn command above for a clean demonstration.

## Automated Testing

Run the service tests from the project root:

```bash
python -m pytest -q
```

Pytest creates a fresh `InMemoryDeviceRepository` and a `DeviceService` for every test via a function-scoped fixture. That isolation prevents a device or alert from one test from changing another test's result. The tests use the actual repository, service, and event implementation without requiring an HTTP test client.

## OpenAPI and Swagger

FastAPI combines route definitions, response metadata, and Pydantic request/response models to generate an OpenAPI schema at `/openapi.json`. Swagger UI at `/docs` reads that schema to display endpoints, models, examples, and documented error responses.

## Error Behavior

- HTTP 404 means a requested device ID does not exist.
- HTTP 409 means a registration attempted to reuse an existing device ID.
- HTTP 422 means request data failed Pydantic validation, such as an unsupported status or an invalid/IPv6 address.

The service raises `DeviceNotFoundError` and `DeviceAlreadyExistsError`, not HTTP errors. The route layer is the boundary that translates those exceptions to HTTP status codes.

## Replacing the Repository Later

A future database-backed repository could implement the same operations (`add_device`, `list_devices`, `get_device`, `update_status`, `save_alert`, and `list_alerts`). The service can continue to depend on those operations, keeping its business rules separate from storage details. This project intentionally does not include a database repository or database dependencies.

## Troubleshooting

- **Import errors:** Run commands from the project root so Python can import the `app` package.
- **No tests discovered or imports fail during pytest:** Run `python -m pytest -q` from the project root, not from inside `tests/`.
- **Package import issues:** Confirm the `__init__.py` files are present in `app/`, `routes/`, `services/`, `repositories/`, and `tests/`.
- **Unexpected missing packages:** Activate the intended virtual environment, then run `python -m pip install -r requirements.txt` using that environment's Python.
- **Port already in use:** Stop the existing Uvicorn process, or start this server on another port with `python -m uvicorn app.main:app --reload --port 8001`.
- **HTTP 422:** Check exact field names and allowed values. Device type must be `router`, `switch`, or `server`; status must be `online` or `offline`; the address must be IPv4.
- **Device already present:** State remains in the current process. Use a different ID or restart Uvicorn to begin with empty in-memory storage.

## Limitations

- No persistence: process restart clears devices and alerts.
- No authentication or authorization.
- No real network monitoring or device pings.
- No concurrency guarantees for simultaneous updates.
- Intended only for learning and local demonstrations, not production operations.