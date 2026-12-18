import { useState, type FormEvent } from 'react'
import { useAuth } from './auth-context'

export default function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await login(username, password)
      setPassword('')
    } catch {
      setError('Unable to sign in. Check your credentials and connection.')
    } finally {
      setLoading(false)
    }
  }

  return <main className="login-page">
    <section className="login-card">
      <p className="eyebrow">NETPULSE / NETWORK OPERATIONS</p>
      <h1>Welcome back</h1>
      <p>Sign in to monitor your network.</p>
      <form onSubmit={submit}>
        <label>Username<input autoComplete="username" required value={username} onChange={(e) => setUsername(e.target.value)} /></label>
        <label>Password<input autoComplete="current-password" required type={visible ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        <button type="button" className="refresh-button" onClick={() => setVisible(!visible)}>{visible ? 'Hide password' : 'Show password'}</button>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" disabled={loading} type="submit">{loading ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </section>
  </main>
}
