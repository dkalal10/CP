import { useEffect, useState, type FormEvent } from 'react'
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

type DeviceRegistration = Omit<Device, 'status'>

const emptyRegistration: DeviceRegistration = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
}

async function fetchDevices(query: URLSearchParams, signal: AbortSignal): Promise<Device[]> {
  const suffix = query.toString()
  const response = await fetch(`/devices${suffix ? `?${suffix}` : ''}`, { signal })
  if (!response.ok) {
    throw new Error(`Device request failed with HTTP ${response.status}`)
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
  const [state, setState] = useState<DashboardState>({ kind: 'loading' })
  const [summary, setSummary] = useState<DashboardState>({ kind: 'loading' })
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
    fetchDevices(new URLSearchParams(), controller.signal)
      .then((devices) => {
        if (!controller.signal.aborted) setSummary({ kind: 'ready', devices })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setSummary({
            kind: 'error',
            message: error instanceof Error ? error.message : 'Unable to load device summary.',
          })
        }
      })
    return () => controller.abort()
  }, [reloadKey])

  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams()
    if (search) query.set('search', search)
    if (status) query.set('status', status)
    if (deviceType) query.set('device_type', deviceType)
    fetchDevices(query, controller.signal)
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
  }, [reloadKey, search, status, deviceType])

  function refreshInventory() {
    setState({ kind: 'loading' })
    setSummary({ kind: 'loading' })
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
      const response = await fetch('/devices', {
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

  const devices = state.kind === 'ready' ? state.devices : []
  const allDevices = summary.kind === 'ready' ? summary.devices : []
  const onlineCount = allDevices.filter((device) => device.status === 'online').length
  const offlineCount = allDevices.filter((device) => device.status === 'offline').length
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
          <div className="heading-actions">
            <button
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
            </button>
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

        <section className="summary-grid" aria-label="Device summary">
          <SummaryCard label="Total devices" value={summary.kind === 'ready' ? allDevices.length : '—'} tone="total" />
          <SummaryCard label="Online" value={summary.kind === 'ready' ? onlineCount : '—'} tone="online" />
          <SummaryCard label="Offline" value={summary.kind === 'ready' ? offlineCount : '—'} tone="offline" />
        </section>
        {summary.kind === 'error' && <p className="form-error" role="alert">Summary unavailable: {summary.message}</p>}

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
  value: number | string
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
