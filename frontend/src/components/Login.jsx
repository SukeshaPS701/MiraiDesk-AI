
import { useState } from 'react'
import {
  ShieldCheck,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  ArrowRight,
  LoaderCircle,
} from 'lucide-react'
import { loginUser } from '../lib/api'

function Login({ onLogin }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      await loginUser(email.trim(), password)
      onLogin()
    } catch (err) {
      setError(err.message || 'Unable to sign in. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="login-page">
      <div className="login-glow login-glow-one" />
      <div className="login-glow login-glow-two" />

      <section className="login-card">
        <div className="login-brand">
          <div className="brand-icon">
            <ShieldCheck size={27} />
          </div>
          <span>
            MiraiDesk<span className="brand-accent">.AI</span>
          </span>
        </div>

        <div className="login-heading">
          <span className="eyebrow">SECURE WORKSPACE</span>
          <h1>Welcome back.</h1>
          <p>Sign in to access your Memory Audit Dashboard.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <label htmlFor="email">Email address</label>

          <div className="login-input-wrap">
            <Mail size={18} />
            <input
              id="email"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="username"
              required
            />
          </div>

          <label htmlFor="password">Password</label>

          <div className="login-input-wrap">
            <LockKeyhole size={18} />
            <input
              id="password"
              type={showPassword ? 'text' : 'password'}
              placeholder="Enter your password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />

            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="login-submit"
            disabled={loading}
          >
            {loading ? (
              <>
                <LoaderCircle size={19} className="spin" />
                Signing in...
              </>
            ) : (
              <>
                Sign in to dashboard
                <ArrowRight size={19} />
              </>
            )}
          </button>
        </form>

        <div className="login-security">
          <LockKeyhole size={15} />
          <span>
            Your connection is protected by JWT authentication.
          </span>
        </div>
      </section>

      <footer className="login-footer">
        MIRAI DESK AI <span>|</span> MEMORY AUDIT SYSTEM
      </footer>
    </main>
  )
}

export default Login
