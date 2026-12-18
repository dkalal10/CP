# Lab 8: NetPulse - Django Fundamentals & Admin

## Independent Workspace

This is a standalone Django implementation of the NetPulse scenario. Open `LAB8_django` as a separate VS Code workspace. It does not import the earlier FastAPI or React code and uses its own `db.sqlite3` in this directory, not the previous NetPulse database. The database, virtual environment and local secrets are excluded from Git.

A Django **project** (`netpulse_django/`) contains settings, root URLs and deployment entry points. The **app** (`devices/`) contains the device model, Admin configuration, views, templates, static CSS, management command and tests. `manage.py` runs project commands.

## Setup

Use Python 3.12 or another Python version supported by Django 5.2. From this directory on Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py showmigrations devices
python manage.py test
```

On Windows PowerShell, create the environment with `python -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. The migration is already included; after changing a model, use `python manage.py makemigrations devices`, review the generated migration, then run `python manage.py migrate`.

This is a local learning configuration, not a production deployment: `DEBUG` is enabled and the fallback secret key is publicly known. Set `DJANGO_SECRET_KEY` to a private value and follow Django's deployment checklist before any deployment. Do not commit credentials or secrets.

## Admin and Routes

Create your own administrator interactively, without sharing the password:

```bash
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

- [Overview](http://127.0.0.1:8085/) shows ORM-derived total, online, offline and distinct location counts and recently registered devices.
- [Inventory](http://127.0.0.1:8085/devices/) displays all device fields and supports server-side search by ID, name, IP or location plus combined type/status filters. Clear removes the filters.
- [Django Admin](http://127.0.0.1:8085/admin/) provides Device add, change and delete actions. Its list supports ID/name/IP search, type/status filters and ID ordering. The dashboard's **Add Device** link reverses the Admin add URL; unauthenticated users are redirected to the login page.

If 8085 is occupied, choose an unused local port. An Admin account is required for actual Admin access; the dashboard is intentionally unauthenticated for local practice. No superuser or credentials are provided by this project.

## Model, ORM and MTV

`Device` has unique `device_id`, `device_name`, `device_type` (Router, Switch, Server), `ip_address`, `status` (Online by default, or Offline), `location` and an automatically populated `created_at`. Django's model validation checks IP addresses; the `device_id` uniqueness constraint is enforced by SQLite. Migrations describe and apply schema changes.

The request flow is **browser -> URL -> view -> model/ORM -> SQLite -> template -> browser**. For example, the overview view aggregates counts, then Django renders the result in `dashboard.html` through template inheritance from `base.html`. Inventory filtering uses `Q` expressions for case-insensitive search and combines those with exact type and status filters.

Explore the ORM after seeding:

```bash
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Online")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="router")
```

`all()` corresponds to selecting rows, `count()` to `COUNT`, exact filters to SQL `WHERE` predicates and `icontains` to a case-insensitive substring match. QuerySets are evaluated when needed.

## Demo Seed

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The management command uses `get_or_create` with `device_id` and defaults. It never resets, deletes or updates existing records. If a learner device already uses a demo ID, it is retained as-is; counts can therefore differ from the fresh-database result. The demo has 15 predefined devices: five of each type, 11 online, four offline and five locations.

Observed on this fresh Lab 8 database:

```text
Created: 15; existing: 0; current total: 15
Created: 0; existing: 15; current total: 15
```

The ORM returned 15 total, 11 online, 4 offline, 5 routers, 3 Chennai devices, 5 names containing `router`, and 5 distinct locations. The local database is ignored by Git; after cloning, run migrations and the seed again to reproduce these results.

## Verification and Evidence

The Django system check and migration consistency check passed. `python manage.py test` ran 11 isolated tests covering model defaults and uniqueness, Admin registration and CRUD, Admin search/filters, overview totals, inventory search/filters, empty results, seed distributions, idempotency and preservation of an existing device. Tests use a separate temporary database.

The live overview showed 15 / 11 / 4 / 5. Search for `Chennai` combined with Router and Online returned one device; Clear restored all 15. Add Device redirected to the Admin login while unauthenticated. Automated tests exercised authenticated Admin operations with a temporary test user; no local superuser was created noninteractively.

![Seeded Django overview](screenshots/dashboard.png)

![Combined inventory filters](screenshots/inventory-filter.png)

For submission, create your own superuser, sign in and capture the Admin Devices list showing the Add and Change controls. Also capture the passing terminal test output and the two seed command outputs. Do not include passwords, `db.sqlite3`, `.venv` or local secrets in submitted source.