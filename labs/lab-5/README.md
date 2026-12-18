# Lab 5: Advanced FastAPI & React Dashboard

## Purpose

This lab extends the same NetPulse FastAPI and SQLite application with a searchable, filterable, pageable device-list API, repeatable demo data, and a React dashboard that reads live records from the API. It does not replace existing devices, alerts, routes, or database files.

## What Was Implemented

- `GET /devices` accepts optional `status`, `device_type`, `search`, `limit`, and `offset` query parameters. Search is case-insensitive across ID, name, type, and IP address. Results are sorted by `device_id` before slicing. No pagination parameters returns all matching devices; `offset` without `limit` uses `DEFAULT_PAGE_SIZE = 20`. `limit` must be 1–100 and `offset` must be non-negative.
- `scripts/seed_devices.py` inserts the 15 specified devices into the existing SQLite database. This API requires a string `device_id`, so each seed ID is deterministic (`DEMO-` plus the uppercased device name). The script skips a row if its name, IP, or generated ID is already present, and reports inserted/skipped totals. It uses the existing `get_session()` transaction boundary and preserves all other records.
- `frontend/` is a React + TypeScript + Vite dashboard. It fetches `/devices` on load, displays counts calculated from the response, and renders device ID, name, type, IP, and status. Loading, empty, error, and retry states are included. The Vite development server proxies `/devices` to `http://127.0.0.1:8000`.
- The dashboard deliberately has no search/filter controls, registration form, authentication, or additional backend endpoints; those are outside this lab level.

## Files

- `app/routes/devices.py` — Declares and validates the list query parameters.
- `app/services/device_service.py` — Applies filtering, case-insensitive search, ID sorting, and optional pagination.
- `scripts/seed_devices.py` — Idempotently seeds the 15 documented demo records.
- `tests/test_request_tracing.py` — Adds isolated API tests for list filtering, sorting, page defaults, and 422 validation.
- `tests/test_seed_devices.py` — Checks the seed script against a temporary SQLite database, including repeat execution and preservation of an unrelated device.
- `frontend/src/App.tsx` — Typed API fetch, summary counts, table, and UI states.
- `frontend/src/App.css` and `frontend/src/index.css` — Dashboard layout and responsive styles.
- `frontend/vite.config.ts` — Same-origin API proxy.
- `frontend/package.json` and `frontend/package-lock.json` — React, TypeScript, Vite, and frontend scripts/dependencies.
- `labs/lab-5/screenshots/netpulse-dashboard.png` — Real screenshot from the running dashboard with API-backed records.

## Setup and Run

From the repository root, install the Python requirements and activate the project's virtual environment as needed. This workspace uses Python 3.12 and Node.js 24 with npm 11.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn app.main:app --reload
```

In a second terminal at the repository root, run the seed script twice to confirm idempotence:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
```

Then install and build the frontend, and start Vite:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal (default: [http://localhost:5173/](http://localhost:5173/)). FastAPI and Swagger remain at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). The SQLite file remains `netpulse.db` in the repository root.

## Verification

The seed command reported `inserted=15, skipped=0` on the first run and `inserted=0, skipped=15` on its second. The unrelated existing devices (`RTR-101`, `SW-102`, and the previously added `RTR-401`) and both existing alerts remained intact.

Live HTTP checks confirmed:

- `GET /devices` returned an ID-sorted JSON list with 18 records.
- `GET /devices?status=offline` returned only offline records.
- `GET /devices?device_type=router` returned only routers.
- `GET /devices?search=Cisco` found the two Cisco-named seed devices regardless of case.
- `GET /devices?limit=5&offset=5` returned five records from the sorted list.
- `GET /devices?limit=101` returned HTTP 422.
- `GET /devices/summary` returned 18 total, 12 online, and 6 offline devices.
- The Vite page's proxied `/devices` request returned HTTP 200, and the dashboard rendered all records with those same summary counts.

The full backend suite passed: **26 passed** (one existing non-failing Starlette/httpx deprecation warning). The frontend `npm run build` and `npm run lint` commands succeeded. Browser checks also exercised the empty and failed-fetch states and successfully retried to restore the live inventory.

![NetPulse React dashboard with API-backed device counts and inventory](screenshots/netpulse-dashboard.png)

*The dashboard shows the live 18-device inventory, with totals calculated from the existing SQLite-backed API response.*