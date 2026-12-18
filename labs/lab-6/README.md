# Lab 6: NetPulse - React Device Management

## Purpose and Learning

This lab continues the same FastAPI, SQLite, and React application from [Lab 5](../lab-5/README.md). An administrator can register a network device and find devices by search, status, and type without leaving the dashboard. The exercise illustrates using an existing API contract, validating inputs and errors, combining server-side filters, and keeping overall counts independent of filtered results.

## Implementation and Files

- [`frontend/src/App.tsx`](../../frontend/src/App.tsx) adds the registration form, API calls, loading and feedback states, search and filter controls, and an unfiltered inventory request for the summary cards. Obsolete inventory requests are aborted when filters change.
- [`frontend/src/App.css`](../../frontend/src/App.css) styles the form and filters within the existing dashboard and stacks them on narrow screens.
- [`app/models.py`](../../app/models.py), [`app/routes/devices.py`](../../app/routes/devices.py), and [`app/services/device_service.py`](../../app/services/device_service.py) provide the existing request validation, registration, and list filtering. No backend endpoint or database schema was changed.
- [`app/db/database.py`](../../app/db/database.py) and [`app/repositories/sqlalchemy_device_repository.py`](../../app/repositories/sqlalchemy_device_repository.py) provide SQLite sessions and persistent storage.
- [`tests/test_request_tracing.py`](../../tests/test_request_tracing.py) verifies the registration contract, duplicate and invalid input responses, combined filters, and empty results against an isolated SQLite database.
- [`frontend/vite.config.ts`](../../frontend/vite.config.ts) proxies `/devices` to the local FastAPI server. [`frontend/package.json`](../../frontend/package.json) defines the React, TypeScript, Vite, build, and lint dependencies. [`requirements.txt`](../../requirements.txt) lists the Python dependencies.

The existing `POST /devices` contract requires `device_id`, `name`, `device_type`, and `ip_address`. IDs are supplied by the caller, not generated. Type is `router`, `switch`, or `server`; the address must be IPv4; ID and name must be nonempty. The optional status defaults to `online`, which the form uses. A successful registration returns HTTP 201; an existing **ID** returns 409 and invalid input returns 422. The existing API does not enforce uniqueness of names or IP addresses.

Search is case-insensitive across device ID, name, type, and IP address. Status and type filters can be combined with search. Existing API sorting and optional `limit`/`offset` behavior remain unchanged; the dashboard does not request pages. Full-inventory counts are calculated from a separate unfiltered response.

## Step-by-Step Approach

1. **Verify the baseline.** Keep the Lab 1-5 application and its SQLite data, activate the Python environment, run the complete backend tests, and start FastAPI. Inspect Swagger's registration schema before choosing fields.
2. **Check registration on the backend.** Exercise `POST /devices`, confirm validation and the 201/409/422 responses, then read the device back from SQLite-backed `GET /devices`. Check that request tracing remains present and that the Vite proxy makes the API available to the frontend. Existing registration needed no backend fix.
3. **Add the form.** Use the required schema fields and existing type choices. Check required inputs, submit to the existing endpoint, show pending and success states, show validation, duplicate, or network errors, and close/reset on success. Reload both inventory and summary while retaining the existing layout.
4. **Build and try registration.** Run the frontend build and development server. Open **Add Device**, submit a fresh ID with a name, type, and IPv4 address, and check the new row and counts. Reload the page to verify persistence.
5. **Check backend filters.** Exercise search, status, type, combined parameters, and a search with no matches. Verify the response is a JSON list and that the pre-existing pagination and ordering remain intact. No backend filtering changes were needed.
6. **Connect React filters.** Send the selected search, status, and device type to `GET /devices` rather than filtering rows locally. Show loading, errors, and an empty result; provide **Clear Filters**. Keep the summary based on the complete unfiltered inventory.
7. **Verify the final dashboard.** Test each filter and a combination, clear them, confirm the counts do not change with filtering, recheck registration and persistence, and run the complete backend suite and frontend production build. Capture the working dashboard.

## Prerequisites and Setup

Use Python 3.11 or newer, a virtual environment, Node.js/npm, and the existing project. SQLite is used through SQLAlchemy; FastAPI and Uvicorn serve the API; React and TypeScript implement the UI; Vite serves it and proxies API requests; pytest runs the backend tests. Preserve the existing `netpulse.db` and its records.

From the repository root, create and activate a virtual environment if needed, and install the listed Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests/ -q
python -m uvicorn app.main:app --reload
```

For Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead of `source .venv/bin/activate`. Keep the API running. In a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed by the server, normally [http://localhost:5173/](http://localhost:5173/). Swagger is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). The default Vite proxy targets port 8000, so keep the API there unless the proxy is configured accordingly.

## Verification

1. In Swagger, inspect `POST /devices`, choose **Try it out**, and submit the following with a **fresh** ID if `RTR-106` already exists:

   ```json
   {
     "device_id": "RTR-106",
     "name": "Chennai-Edge-Router",
     "device_type": "router",
     "ip_address": "192.168.80.10"
   }
   ```

   Confirm HTTP 201 and `status: "online"`. Run `GET /devices`, refresh, and find the device. Submit the same ID again and confirm HTTP 409 with `Device ID already exists`; an invalid IPv4 address returns 422. Use a different fresh ID when testing the dashboard form.
2. Open **Add Device**, enter the required values, and select a type. Submit, confirm the success message and the new table row, and reload the page to confirm persistence. Try a duplicate ID and an invalid IPv4 address and confirm the displayed errors.
3. Search for `Chennai`; choose **Online** and **Router** together and confirm matching rows. Switch to **Offline** to check an empty result when no row matches all three conditions. Select **Clear Filters** to restore the full inventory. Try each status and device type separately; the total, online, and offline cards should continue to reflect the full inventory.
4. With the API running, the following commands exercise the same backend filters:

   ```bash
   curl "http://127.0.0.1:8000/devices?search=Chennai"
   curl "http://127.0.0.1:8000/devices?status=offline"
   curl "http://127.0.0.1:8000/devices?device_type=router"
   curl "http://127.0.0.1:8000/devices?search=Chennai&status=online&device_type=router"
   curl "http://127.0.0.1:8000/devices?search=NoSuchDevice"
   ```

   The last request returns `[]` if no device matches that text. Other results depend on the database.
5. Run `python -m pytest tests/ -q` from the repository root and `npm run build` from `frontend/`. `npm run lint` is also available in `frontend/`.

## Verified Result

The backend suite passed **27 tests**, with one non-failing Starlette/httpx deprecation warning. The React production build and lint succeeded. In the live dashboard, registering `RTR-106` returned an online device, a repeated ID returned 409, and an invalid IPv4 address returned 422. The device remained after a page reload. Swagger registration of `RTR-107` also returned 201 with an `X-Request-ID`. Search, combined filters, empty results, clear, full-inventory counts, mobile layout, and recovery after simulated network failures were exercised. After both registrations the database contained 20 devices: 14 online and 6 offline; counts will differ with other data.

![Lab 6 live NetPulse dashboard showing registration controls, filters, counts and device inventory](screenshots/lab-6-final-output.png)

*The running dashboard shows the new Chennai router in the SQLite-backed inventory and the full-inventory summary.*

## Scope and Limitations

This lab adds no pagination controls, status editing, authentication, Docker, or cloud deployment. The API's existing pagination remains available to API clients. NetPulse uses simulated probes, not real network monitoring. A registration permanently adds a record to the current SQLite database; the existing API has no delete endpoint.
