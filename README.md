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
8. **Lab 8: Django Fundamentals & Admin** — Builds an independent Django device inventory, Admin, ORM seed and server-rendered dashboard. **Status: Completed.** [Detailed Lab 8 documentation](LAB8_django/README.md)
9. **Lab 9: Authentication & Secure Coding** — Adds Argon2 passwords, JWT login, database-backed Admin/Viewer authorization, and a protected React dashboard. Demo passwords must be configured locally before seeding. [Detailed Lab 9 documentation](labs/lab-9/README.md) | [Security assessment](SECURITY_ASSESSMENT.md)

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
- `LAB8_django/` — Independent Django project, application, tests, and Lab 8 documentation; it does not use the earlier SQLite database.
- `labs/lab-9/` — Authentication lab instructions and synthetic-data browser evidence.