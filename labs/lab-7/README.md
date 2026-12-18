# Lab 7: NetPulse - Advanced SQLite Analytics

## Purpose

This lab extends the existing FastAPI, SQLAlchemy, SQLite and React application from [Lab 6](../lab-6/README.md). Device distributions and alert insights are computed from SQLite and displayed alongside the existing registration, filters and inventory. No database was replaced and no existing device or alert was deleted.

## Schema and Implementation

- `devices`: `device_id` (primary key), `name`, `device_type`, `ip_address`, `status`.
- `alerts`: `id` (primary key), `device_id`, `message`, `timestamp`. The association is `alerts.device_id = devices.device_id`; the existing schema does not declare a foreign-key constraint.
- [`app/repositories/analytics_repository.py`](../../app/repositories/analytics_repository.py) computes grouped type and status counts, per-device alert counts, repeated-alert devices and latest alerts. [`app/routes/analytics.py`](../../app/routes/analytics.py) exposes the read-only `GET /analytics/devices`; [`app/models.py`](../../app/models.py) defines the response. Existing tracing and request-scoped sessions are retained.
- [`frontend/src/App.tsx`](../../frontend/src/App.tsx), [`frontend/src/App.css`](../../frontend/src/App.css) and [`frontend/vite.config.ts`](../../frontend/vite.config.ts) display and proxy the analytics; registration and filtering remain in place. Analytics refresh after registration or the refresh button.
- [`scripts/seed_demo_alerts.py`](../../scripts/seed_demo_alerts.py) backs up the database before inserting or cleaning up four explicitly marked demo alerts. [`tests/test_analytics.py`](../../tests/test_analytics.py) and [`tests/test_demo_alerts.py`](../../tests/test_demo_alerts.py) use isolated SQLite files.

`COUNT` and `GROUP BY` compute totals. A `LEFT OUTER JOIN` keeps devices with zero alerts; an `INNER JOIN` associates alerts with device names; `HAVING COUNT(alerts.id) > 1` finds repeat alerts. The latest-alert correlated subquery uses `AND`/`OR` to select the newest timestamp per device and breaks ties by highest alert ID. `ORDER BY` makes results deterministic. Latest alerts are limited to the ten most recent devices, not the ten most recent alert rows.

`total_alerts` counts every alert row, including possible orphaned rows. Joined results and latest alerts include only alerts whose device exists. The per-device list includes zero counts. Empty databases return zero totals and empty lists. Device type/status values in the response reflect the database; types with no devices are omitted.

## Run and Verify

From the project root on Linux:

```bash
source .venv/bin/activate
python -m pytest -q
python -m uvicorn app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the displayed Vite URL and [Swagger](http://127.0.0.1:8000/docs), then execute `GET /analytics/devices`. On Windows activate `.venv\Scripts\Activate.ps1` instead. The Vite proxy expects the API on port 8000.

Run the demo from the project root. Each invocation first makes a consistent SQLite backup in `~/netpulse-backups/`; the database must already exist and have at least one device. The script selects existing devices deterministically, preferring `RTR-103` when present. It never changes devices and skips already present exact demo messages.

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py   # inserts zero on the second run
python scripts/seed_demo_alerts.py --cleanup  # removes only the four exact demo messages
```

Use `--db PATH` and `--backup-dir PATH` to select another existing database or backup directory. Cleanup also makes a backup. The reserved exact messages identify the demo records: do not reuse them for real alerts. To restore an entire backup, stop the application and copy the chosen backup over the database only after deciding to discard all subsequent changes; the targeted cleanup command is preferable when retaining later work.

An example response excerpt from this database after seeding:

```json
{
  "total_devices": 20,
  "online_devices": 14,
  "offline_devices": 6,
  "by_type": [
    {"device_type": "router", "total": 9, "online": 5, "offline": 4},
    {"device_type": "server", "total": 5, "online": 4, "offline": 1},
    {"device_type": "switch", "total": 6, "online": 5, "offline": 1}
  ],
  "by_status": {"offline": 6, "online": 14},
  "total_alerts": 6,
  "repeated_alert_devices": [
    {"device_id": "DEMO-ACCESS-SWITCH-05", "name": "Access-Switch-05", "alert_count": 2}
  ]
}
```

The full response also contains `alerts_per_device` and `latest_alerts`, including alert IDs, device names, messages and timestamps. Counts depend on the learner's database.

## Verified Results

- Before seeding: 20 devices, 14 online, 6 offline, and 2 existing alerts. After seeding: 6 alerts total, including demo IDs 3, 4, 5 and 6. The second run inserted none and skipped all four. `DEMO-ACCESS-SWITCH-05` has two alerts; the latest per-device IDs were 6, 5, 4, 2 and 1. `RTR-103` was not present in this database.
- First, pre-seed backup: `/home/abrajpoo615/netpulse-backups/netpulse-before-lab7-20261204T094509821976Z.db`. The second run created another backup. Backups and the live database are local data and are not part of the source archive.
- SQLite `PRAGMA integrity_check` returned `ok`. `EXPLAIN QUERY PLAN` showed the device primary-key index and an automatic covering index for the left join, plus a temporary B-tree for grouping. The latest correlated subquery scans alerts and uses a temporary B-tree for ordering. No permanent index was added for this six-alert dataset; benchmark and reconsider an index on alert device and timestamp as data grows.
- `python -m pytest -q`: 31 passed with one existing Starlette/httpx deprecation warning. `git diff --check` passed. `npm run build` passed separately.
- The live dashboard showed the real counts, repeated-alert row and latest alert cards. The displayed values are not hardcoded and are independent of inventory filters. Search and clear filters were checked on mobile; a mocked successful registration triggered an analytics refresh without adding a device.

![Lab 7 device and alert analytics dashboard](screenshots/lab-7-dashboard.png)

![Swagger analytics request and HTTP 200 response](screenshots/lab-7-swagger.png)

## Scope

No authentication, cloud services, database reset, pagination controls or status editor were introduced. The supplied numbered prompt and checkpoint files were not present in this repository; their instructions were followed from the lab text. Source archives should contain only reviewed tracked files, not SQLite data, backups, secrets, dependencies or build outputs.