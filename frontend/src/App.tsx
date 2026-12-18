import { useEffect, useState, type FormEvent } from 'react'
import './App.css'
import { useAuth } from './auth-context'
import LoginPage from './LoginPage'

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

type DeviceRegistration = Omit<Device, 'status'>

type AlertCount = { device_id: string; name: string; alert_count: number }
type DeviceAnalytics = {
  total_devices: number
  online_devices: number
  offline_devices: number
  by_type: { device_type: string; total: number; online: number; offline: number }[]
  by_status: Record<string, number>
  total_alerts: number
  alerts_per_device: AlertCount[]
  repeated_alert_devices: AlertCount[]
  latest_alerts: { id: number; device_id: string; name: string; message: string; timestamp: string }[]
}
type AnalyticsState =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; data: DeviceAnalytics }

const emptyRegistration: DeviceRegistration = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
}

async function fetchDevices(query: URLSearchParams, signal: AbortSignal, request: (path: string, init?: RequestInit) => Promise<Response>): Promise<Device[]> {
  const suffix = query.toString()
  const response = await request(`/devices${suffix ? `?${suffix}` : ''}`, { signal })
  if (!response.ok) {
    throw new Error(response.status === 403 ? 'Insufficient permissions.' : `Device request failed with HTTP ${response.status}`)
  }
  const records: unknown = await response.json()
  if (!Array.isArray(records)) {
    throw new Error('The device service returned an unexpected response.')
  }
  return records as Device[]
}

async function registrationError(response: Response): Promise<string> {
  const body: unknown = await response.json()
  if (typeof body === 'object' && body !== null && 'detail' in body) {
    const detail = body.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const messages = detail
        .filter((item): item is { msg: string } =>
          typeof item === 'object' && item !== null && typeof item.msg === 'string',
        )
        .map((item) => item.msg)
      if (messages.length) return messages.join('; ')
    }
  }
  return `Registration failed with HTTP ${response.status}`
}

function App() {
  const { session } = useAuth()
  return session ? <Dashboard key={session.token} /> : <LoginPage />
}

function Dashboard() {
  const { session, request, logout } = useAuth()
  const [state, setState] = useState<DashboardState>({ kind: 'loading' })
  const [analytics, setAnalytics] = useState<AnalyticsState>({ kind: 'loading' })
  const [reloadKey, setReloadKey] = useState(0)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [deviceType, setDeviceType] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [registration, setRegistration] = useState<DeviceRegistration>(emptyRegistration)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    request('/analytics/devices', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(response.status === 403 ? 'Insufficient permissions.' : `Analytics request failed with HTTP ${response.status}`)
        return response.json() as Promise<DeviceAnalytics>
      })
      .then((data) => {
        if (!controller.signal.aborted) setAnalytics({ kind: 'ready', data })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setAnalytics({
            kind: 'error',
            message: error instanceof Error ? error.message : 'Unable to load analytics.',
          })
        }
      })
    return () => controller.abort()
  }, [reloadKey, request])

  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams()
    if (search) query.set('search', search)
    if (status) query.set('status', status)
    if (deviceType) query.set('device_type', deviceType)
    fetchDevices(query, controller.signal, request)
      .then((devices) => {
        if (!controller.signal.aborted) setState({ kind: 'ready', devices })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({
            kind: 'error',
            message: error instanceof Error ? error.message : 'Unable to load the device inventory.',
          })
        }
      })
    return () => controller.abort()
  }, [reloadKey, search, status, deviceType, request])

  function refreshInventory() {
    setState({ kind: 'loading' })
    setAnalytics({ kind: 'loading' })
    setReloadKey((key) => key + 1)
  }

  async function submitRegistration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const device = {
      ...registration,
      device_id: registration.device_id.trim(),
      name: registration.name.trim(),
      ip_address: registration.ip_address.trim(),
    }
    if (!device.device_id || !device.name || !device.ip_address) {
      setFormError('Device ID, name and IP address are required.')
      return
    }
    setSubmitting(true)
    setFormError('')
    try {
      const response = await request('/devices', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(device),
      })
      if (!response.ok) {
        let message = `Registration failed with HTTP ${response.status}`
        if (response.headers.get('content-type')?.includes('application/json')) {
          message = await registrationError(response)
        }
        throw new Error(message)
      }
      setFormOpen(false)
      setRegistration(emptyRegistration)
      setSuccess(`Device ${device.device_id} registered successfully.`)
      refreshInventory()
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to register the device.')
    } finally {
      setSubmitting(false)
    }
  }

  async function changeStatus(device: Device) {
    setFormError('')
    try {
      const response = await request(`/devices/${encodeURIComponent(device.device_id)}/status`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: device.status === 'online' ? 'offline' : 'online' }),
      })
      if (!response.ok) throw new Error(response.status === 403 ? 'Insufficient permissions.' : `Status update failed with HTTP ${response.status}`)
      refreshInventory()
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to update status.')
    }
  }

  const devices = state.kind === 'ready' ? state.devices : []
  const analyticsData = analytics.kind === 'ready' ? analytics.data : null
  const filtered = Boolean(search || status || deviceType)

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
          <span>{session?.user.username} ({session?.user.role})</span>
          <button type="button" className="refresh-button" onClick={logout}>Logout</button>
          <a className="api-link" href="http://127.0.0.1:8001/docs" target="_blank" rel="noreferrer">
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
          <div className="heading-actions">
            {session?.user.role === 'admin' && <button
              className="primary-button"
              type="button"
              onClick={() => {
                setRegistration(emptyRegistration)
                setFormError('')
                setSuccess('')
                setFormOpen(true)
              }}
            >
              Add Device
            </button>}
            <button
              className="refresh-button"
              type="button"
              onClick={refreshInventory}
              disabled={state.kind === 'loading'}
            >
              Refresh inventory
            </button>
          </div>
        </section>

        {formOpen && (
          <section className="registration-section" aria-labelledby="registration-title">
            <h2 id="registration-title">Add Device</h2>
            <form onSubmit={submitRegistration}>
              <div className="form-grid">
                <label>
                  Device ID
                  <input required value={registration.device_id} onChange={(event) => setRegistration({ ...registration, device_id: event.target.value })} />
                </label>
                <label>
                  Device name
                  <input required value={registration.name} onChange={(event) => setRegistration({ ...registration, name: event.target.value })} />
                </label>
                <label>Device type
                  <select value={registration.device_type} onChange={(event) => {
                    const value = event.target.value
                    if (value === 'router' || value === 'switch' || value === 'server') {
                      setRegistration({ ...registration, device_type: value })
                    }
                  }}>
                    <option value="router">Router</option>
                    <option value="switch">Switch</option>
                    <option value="server">Server</option>
                  </select>
                </label>
                <label>
                  IP address
                  <input required value={registration.ip_address} onChange={(event) => setRegistration({ ...registration, ip_address: event.target.value })} placeholder="192.168.80.10" />
                </label>
              </div>
              {formError && <p className="form-error" role="alert">{formError}</p>}
              <div className="form-actions">
                <button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Adding device…' : 'Save device'}</button>
                <button className="refresh-button" type="button" disabled={submitting} onClick={() => setFormOpen(false)}>Cancel</button>
              </div>
            </form>
          </section>
        )}
        {success && <p className="success-message" role="status">{success}</p>}
        {!formOpen && formError && <p className="form-error" role="alert">{formError}</p>}

        <section className="summary-grid" aria-label="Device summary">
          <SummaryCard label="Total devices" value={analyticsData?.total_devices ?? '—'} tone="total" />
          <SummaryCard label="Online" value={analyticsData?.online_devices ?? '—'} tone="online" />
          <SummaryCard label="Offline" value={analyticsData?.offline_devices ?? '—'} tone="offline" />
        </section>
        {analytics.kind === 'loading' && <p role="status">Loading analytics…</p>}
        {analytics.kind === 'error' && <p className="form-error" role="alert">Analytics unavailable: {analytics.message}</p>}
        {analyticsData && <AnalyticsView data={analyticsData} />}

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

          <div className="filter-bar">
            <label>
              Search
              <input type="search" value={search} onChange={(event) => { setState({ kind: 'loading' }); setSearch(event.target.value) }} placeholder="Search devices" />
            </label>
            <label>Status
              <select value={status} onChange={(event) => { setState({ kind: 'loading' }); setStatus(event.target.value) }}>
                <option value="">All</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label>Device type
              <select value={deviceType} onChange={(event) => { setState({ kind: 'loading' }); setDeviceType(event.target.value) }}>
                <option value="">All</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            <button className="refresh-button" type="button" onClick={() => { if (filtered) setState({ kind: 'loading' }); setSearch(''); setStatus(''); setDeviceType('') }}>Clear Filters</button>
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
              <button type="button" onClick={refreshInventory}>
                Try again
              </button>
            </div>
          )}

          {state.kind === 'ready' && devices.length === 0 && (
            <div className="message-state empty-state" role="status">
              <strong>{filtered ? 'No matching devices' : 'No devices registered'}</strong>
              <p>{filtered ? 'Try changing or clearing the filters.' : 'The inventory is empty.'}</p>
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
                    {session?.user.role === 'admin' && <th scope="col">Action</th>}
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
                      {session?.user.role === 'admin' && <td><button className="refresh-button" type="button" onClick={() => void changeStatus(device)}>Set {device.status === 'online' ? 'offline' : 'online'}</button></td>}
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
  value: number | string
  tone: 'total' | 'online' | 'offline'
}

function AnalyticsView({ data }: { data: DeviceAnalytics }) {
  return (
    <div className="analytics-layout">
      <section className="analytics-section" aria-labelledby="device-analytics-title">
        <div className="analytics-heading">
          <h2 id="device-analytics-title">Device Analytics</h2>
          <div className="chart-legend"><span className="legend-online" /> Online <span className="legend-offline" /> Offline</div>
        </div>
        {data.by_type.length === 0 ? <p className="analytics-empty">No devices registered.</p> : (
          <div className="distribution">
            {data.by_type.map((group) => (
              <div className="distribution-row" key={group.device_type}>
                <div className="distribution-label"><strong>{group.device_type}</strong><span>{group.online} online / {group.offline} offline</span></div>
                <div className="bar-track" role="img" aria-label={`${group.device_type}: ${group.online} online and ${group.offline} offline`}>
                  <span className="bar-online" style={{ width: `${group.total ? group.online / group.total * 100 : 0}%` }} />
                  <span className="bar-offline" style={{ width: `${group.total ? group.offline / group.total * 100 : 0}%` }} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
      <section className="analytics-section" aria-labelledby="alert-analytics-title">
        <div className="analytics-heading"><h2 id="alert-analytics-title">Alert Analytics</h2></div>
        <div className="alert-totals"><div><strong>{data.total_alerts}</strong><span>Total alerts</span></div><div><strong>{data.repeated_alert_devices.length}</strong><span>Repeated-alert devices</span></div></div>
        <h3>Repeated alerts</h3>
        {data.repeated_alert_devices.length === 0 ? <p className="analytics-empty">No repeated alerts.</p> : (
          <div className="table-scroll"><table><thead><tr><th>Device</th><th>Name</th><th>Alerts</th></tr></thead><tbody>
            {data.repeated_alert_devices.map((device) => <tr key={device.device_id}><td className="device-id">{device.device_id}</td><td>{device.name}</td><td>{device.alert_count}</td></tr>)}
          </tbody></table></div>
        )}
        <h3>Latest alerts by device</h3>
        {data.latest_alerts.length === 0 ? <p className="analytics-empty">No alerts recorded.</p> : (
          <div className="latest-alerts">{data.latest_alerts.map((alert) => (
            <article className="latest-alert" key={alert.id}><div><strong>{alert.name}</strong><span>{alert.device_id}</span></div><p>{alert.message}</p><time dateTime={alert.timestamp}>{new Date(alert.timestamp.endsWith('Z') || /[+-]\d\d:\d\d$/.test(alert.timestamp) ? alert.timestamp : `${alert.timestamp}Z`).toLocaleString()}</time></article>
          ))}</div>
        )}
      </section>
    </div>
  )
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
