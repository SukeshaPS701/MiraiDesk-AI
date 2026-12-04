
import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  ShieldCheck,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  CalendarDays,
  Sparkles,
  AlertCircle,
} from 'lucide-react'

import Login from './components/Login'
import Sidebar from './components/Sidebar'
import StatCard from './components/StatCard'
import AuditTable from './components/AuditTable'

import {
  getToken,
  getCurrentUser,
  getAuditLogs,
  clearToken,
  logoutUser,
} from './lib/api'

import './App.css'

const PAGE_SIZE = 20

function App() {
  const [authenticated, setAuthenticated] = useState(
    () => Boolean(getToken())
  )

  const [checkingAuth, setCheckingAuth] = useState(
    () => Boolean(getToken())
  )

  const [user, setUser] = useState(null)
  const [logs, setLogs] = useState([])

  const [loading, setLoading] = useState(false)
  const [auditError, setAuditError] = useState('')

  const [skip, setSkip] = useState(0)
  const [refreshKey, setRefreshKey] = useState(0)
  const [activePage, setActivePage] = useState('audit')

  // Verify the current session and retrieve the user
  useEffect(() => {
    let cancelled = false

    async function verifySession() {
      if (!authenticated) {
        setCheckingAuth(false)
        setUser(null)
        return
      }

      setCheckingAuth(true)

      try {
        const currentUser = await getCurrentUser()

        if (!cancelled) {
          setUser(currentUser)
        }
      } catch {
        if (!cancelled) {
          clearToken()
          setAuthenticated(false)
          setUser(null)
        }
      } finally {
        if (!cancelled) {
          setCheckingAuth(false)
        }
      }
    }

    verifySession()

    return () => {
      cancelled = true
    }
  }, [authenticated])

  // Retrieve the authenticated user's audit history
  useEffect(() => {
    if (!authenticated || !user) {
      return
    }

    let cancelled = false

    async function loadAuditLogs() {
      setLoading(true)
      setAuditError('')

      try {
        const response = await getAuditLogs(skip, PAGE_SIZE)

        if (!cancelled) {
          setLogs(Array.isArray(response.data) ? response.data : [])
        }
      } catch (error) {
        if (!cancelled) {
          setLogs([])
          setAuditError(error.message || 'Unable to load audit history.')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadAuditLogs()

    return () => {
      cancelled = true
    }
  }, [authenticated, user, skip, refreshKey])

  // Calculate statistics from the currently loaded page
  const statistics = useMemo(() => {
    const successful = logs.filter(
      (log) => log.status?.toLowerCase() === 'success'
    ).length

    const failed = logs.filter(
      (log) => log.status?.toLowerCase() === 'failed'
    ).length

    const deleted = logs.reduce(
      (total, log) => total + (Number(log.deleted_count) || 0),
      0
    )

    return {
      total: logs.length,
      successful,
      failed,
      deleted,
    }
  }, [logs])

  function handleLogin() {
    setAuthenticated(true)
    setCheckingAuth(true)
  }

  function handleLogout() {
    logoutUser()
    setAuthenticated(false)
    setUser(null)
    setLogs([])
    setSkip(0)
    setAuditError('')
  }

  function handleRefresh() {
    setRefreshKey((current) => current + 1)
  }

  function handleNextPage() {
    if (logs.length === PAGE_SIZE) {
      setSkip((current) => current + PAGE_SIZE)
    }
  }

  function handlePreviousPage() {
    setSkip((current) => Math.max(0, current - PAGE_SIZE))
  }

  // Authentication verification screen
  if (checkingAuth) {
    return (
      <main className="app-loading">
        <div className="loading-brand">
          <ShieldCheck size={32} />
          <span>MiraiDesk<span className="brand-accent">.AI</span></span>
        </div>

        <div className="loading-spinner" />

        <p>Securing your workspace...</p>
      </main>
    )
  }

  // Login screen
  if (!authenticated) {
    return <Login onLogin={handleLogin} />
  }

  // Main dashboard
  return (
    <div className="dashboard-layout">
      <Sidebar
        user={user}
        activePage={activePage}
        onNavigate={(page) => {
          if (page === 'audit' || page === 'overview') {
            setActivePage(page)
          }
        }}
        onLogout={handleLogout}
      />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <div className="breadcrumb">
              WORKSPACE <span>/</span> MEMORY AUDIT
            </div>

            <h1>
              {activePage === 'overview'
                ? 'Workspace overview'
                : 'Memory audit'}
            </h1>

            <p>
              Monitor memory security and track deletion activity.
            </p>
          </div>

          <div className="header-actions">
            <div className="live-indicator">
              <span />
              API connected
            </div>

            <button
              type="button"
              className="refresh-button"
              onClick={handleRefresh}
              disabled={loading}
            >
              <RefreshCw
                size={17}
                className={loading ? 'spin' : ''}
              />
              Refresh
            </button>
          </div>
        </header>

        <section className="welcome-banner">
          <div className="welcome-content">
            <div className="welcome-label">
              <Sparkles size={15} />
              MEMORY SECURITY CENTER
            </div>

            <h2>
              Welcome back, {user?.username || 'User'}.
            </h2>

            <p>
              Your memory audit activity is organized and ready
              for review.
            </p>
          </div>

          <div className="welcome-icon">
            <ShieldCheck size={65} />
          </div>
        </section>

        <section className="stats-section">
          <div className="section-heading">
            <div>
              <h2>Activity overview</h2>
              <p>Statistics for the currently loaded page.</p>
            </div>

            <span className="period-label">
              <CalendarDays size={15} />
              Latest {PAGE_SIZE} records
            </span>
          </div>

          <div className="stats-grid">
            <StatCard
              title="Audit events"
              value={statistics.total}
              description="Records on this page"
              icon={Activity}
              accent="blue"
            />

            <StatCard
              title="Successful events"
              value={statistics.successful}
              description="Successful operations"
              icon={ShieldCheck}
              accent="green"
            />

            <StatCard
              title="Failed events"
              value={statistics.failed}
              description="Operations marked failed"
              icon={AlertCircle}
              accent="red"
            />

            <StatCard
              title="Memories deleted"
              value={statistics.deleted}
              description="Across loaded records"
              icon={RefreshCw}
              accent="purple"
            />
          </div>
        </section>

        {auditError && (
          <div className="dashboard-error" role="alert">
            <AlertCircle size={18} />
            <span>{auditError}</span>

            <button type="button" onClick={handleRefresh}>
              Try again
            </button>
          </div>
        )}

        <AuditTable
          logs={logs}
          loading={loading}
          error=""
        />

        <div className="pagination">
          <span>
            Showing {logs.length} records
            {skip > 0 ? ` from offset ${skip}` : ''}
          </span>

          <div className="pagination-actions">
            <button
              type="button"
              onClick={handlePreviousPage}
              disabled={skip === 0 || loading}
            >
              <ChevronLeft size={17} />
              Previous
            </button>

            <button
              type="button"
              onClick={handleNextPage}
              disabled={logs.length < PAGE_SIZE || loading}
            >
              Next
              <ChevronRight size={17} />
            </button>
          </div>
        </div>

        <footer className="dashboard-footer">
          <span>© 2026 MiraiDesk AI</span>
          <span>
            <ShieldCheck size={14} />
            Secure memory audit system
          </span>
        </footer>
      </main>
    </div>
  )
}

export default App
