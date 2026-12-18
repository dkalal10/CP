# NetPulse React frontend

The dashboard uses in-memory authentication and proxies API requests to FastAPI on
`127.0.0.1:8001`. It must be started alongside the backend, after configuring
and seeding local demo users. See the [Lab 9 guide](../labs/lab-9/README.md) for
setup, permissions, testing and limitations.

```bash
npm install
npm run build
npm run dev
```
