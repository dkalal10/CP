import { useEffect, useState } from 'react'
import './App.css'

type DeviceStatus = 'online' | 'offline'
type DeviceType = 'router' | 'switch' | 'server'

type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

type DashboardState =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; devices: Device[] }

function App() {
  const [state, setState] = useState<DashboardState>({ kind: 'loading' })
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setState({ kind: 'loading' })

      try {
        const response = await fetch('/devices', { signal: controller.signal })
        if (!response.ok) {
          throw new Error(`Device request failed with HTTP ${response.status}`)
        }

        const records: unknown = await response.json()
        if (!Array.isArray(records)) {
          throw new Error('The device service returned an unexpected response.')
        }

        setState({ kind: 'ready', devices: records as Device[] })
      } catch (error) {
        if (controller.signal.aborted) return

        setState({
          kind: 'error',
          message:
            error instanceof Error
              ? error.message
              : 'Unable to load the device inventory.',
        })
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [reloadKey])

  const devices = state.kind === 'ready' ? state.devices : []
  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse home">
          <span className="brand-mark" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <span>NetPulse</span>
        </a>
        <div className="topbar-meta">
          <span className="environment"><span /> Live inventory</span>
          <a className="api-link" href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">
            API docs
          </a>
        </div>
      </header>

      <main className="dashboard">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">NETWORK OPERATIONS / INVENTORY</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">Live status across your managed network.</p>
          </div>
          <button
            className="refresh-button"
            type="button"
            onClick={() => setReloadKey((key) => key + 1)}
            disabled={state.kind === 'loading'}
          >
            Refresh inventory
          </button>
        </section>

        <section className="summary-grid" aria-label="Device summary">
          <SummaryCard label="Total devices" value={devices.length} tone="total" />
          <SummaryCard label="Online" value={onlineCount} tone="online" />
          <SummaryCard label="Offline" value={offlineCount} tone="offline" />
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title">
          <div className="section-heading">
            <div>
              <h2 id="inventory-title">All devices</h2>
              <p>Registered network equipment</p>
            </div>
            {state.kind === 'ready' && (
              <span className="record-count">{devices.length} records</span>
            )}
          </div>

          {state.kind === 'loading' && (
            <div className="message-state" role="status" aria-live="polite">
              <span className="loading-indicator" aria-hidden="true" />
              Loading device inventory…
            </div>
          )}

          {state.kind === 'error' && (
            <div className="message-state error-state" role="alert">
              <div>
                <strong>Inventory unavailable</strong>
                <p>{state.message}</p>
              </div>
              <button type="button" onClick={() => setReloadKey((key) => key + 1)}>
                Try again
              </button>
            </div>
          )}

          {state.kind === 'ready' && devices.length === 0 && (
            <div className="message-state empty-state" role="status">
              <strong>No devices registered</strong>
              <p>The inventory is empty.</p>
            </div>
          )}

          {state.kind === 'ready' && devices.length > 0 && (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Device ID</th>
                    <th scope="col">Name</th>
                    <th scope="col">Type</th>
                    <th scope="col">IP address</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((device) => (
                    <tr key={device.device_id}>
                      <td className="device-id">{device.device_id}</td>
                      <td className="device-name">{device.name}</td>
                      <td className="device-type">{device.device_type}</td>
                      <td className="device-ip">{device.ip_address}</td>
                      <td>
                        <span className={`status-pill status-${device.status}`}>
                          <span aria-hidden="true" />
                          {device.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <footer className="dashboard-footer">
          <span>NETPULSE OPERATIONS</span>
          <span>Inventory synced from FastAPI</span>
        </footer>
      </main>
    </div>
  )
}

type SummaryCardProps = {
  label: string
  value: number
  tone: 'total' | 'online' | 'offline'
}

function SummaryCard({ label, value, tone }: SummaryCardProps) {
  return (
    <article className={`summary-card summary-${tone}`}>
      <div className="summary-card-top">
        <span>{label}</span>
        <span className="summary-mark" aria-hidden="true" />
      </div>
      <strong>{value}</strong>
    </article>
  )
}

export default App
