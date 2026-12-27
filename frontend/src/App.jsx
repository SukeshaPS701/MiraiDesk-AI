
import {
  lazy,
  Suspense,
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  Activity,
  ShieldCheck,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  CalendarDays,
  Sparkles,
  AlertCircle,
  Download,
} from 'lucide-react'

import Login from './components/Login'
import Sidebar from './components/Sidebar'
import StatCard from './components/StatCard'
import AuditTable from './components/AuditTable'
import AuditFilters from './components/AuditFilters'
import Chat from './components/Chat'

// Load analytics only when the component is needed
const AuditAnalytics = lazy(
  () => import('./components/AuditAnalytics')
)

import {
  getToken,
  getCurrentUser,
  getAuditLogs,
  getAuditAnalytics,
  exportAuditLogs,
  clearToken,
  logoutUser,
} from './lib/api'

import './App.css'

const PAGE_SIZE = 20

const INITIAL_FILTERS = {
  search: '',
  start_date: '',
  end_date: '',
  event_type: '',
  status: '',
}

function App() {
  const [authenticated, setAuthenticated] = useState(
    () => Boolean(getToken())
  )

  const [checkingAuth, setCheckingAuth] = useState(
    () => Boolean(getToken())
  )

  const [user, setUser] = useState(null)
  const [logs, setLogs] = useState([])

  const [analytics, setAnalytics] = useState(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(false)
  const [analyticsError, setAnalyticsError] = useState('')

  const [loading, setLoading] = useState(false)
  const [auditError, setAuditError] = useState('')

  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')

  const [skip, setSkip] = useState(0)
  const [refreshKey, setRefreshKey] = useState(0)
  const [activePage, setActivePage] = useState('audit')

  const [filters, setFilters] = useState(INITIAL_FILTERS)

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

  // Retrieve paginated audit history
  useEffect(() => {
    if (!authenticated || !user) {
      return
    }

    let cancelled = false

    async function loadAuditLogs() {
      setLoading(true)
      setAuditError('')

      try {
        const response = await getAuditLogs(
          skip,
          PAGE_SIZE,
          filters
        )

        if (!cancelled) {
          setLogs(
            Array.isArray(response.data) ? response.data : []
          )
        }
      } catch (error) {
        if (!cancelled) {
          setLogs([])
          setAuditError(
            error.message || 'Unable to load audit history.'
          )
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
  }, [authenticated, user, skip, refreshKey, filters])

  // Retrieve analytics across all matching audit records
  useEffect(() => {
    if (!authenticated || !user) {
      return
    }

    let cancelled = false

    async function loadAnalytics() {
      setAnalyticsLoading(true)
      setAnalyticsError('')

      try {
        const response = await getAuditAnalytics(filters)

        if (!cancelled) {
          setAnalytics(response?.data || null)
        }
      } catch (error) {
        if (!cancelled) {
          setAnalytics(null)
          setAnalyticsError(
            error.message || 'Unable to load audit analytics.'
          )
        }
      } finally {
        if (!cancelled) {
          setAnalyticsLoading(false)
        }
      }
    }

    loadAnalytics()

    return () => {
      cancelled = true
    }
  }, [authenticated, user, refreshKey, filters])

  // Calculate statistics from the currently loaded page
  const statistics = useMemo(() => {
    const successful = logs.filter(
      (log) => log.status?.toLowerCase() === 'success'
    ).length

    const failed = logs.filter(
      (log) => log.status?.toLowerCase() === 'failed'
    ).length

    const deleted = logs.reduce(
      (total, log) =>
        total + (Number(log.deleted_count) || 0),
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
    setAnalytics(null)
    setAnalyticsError('')
    setSkip(0)
    setFilters({ ...INITIAL_FILTERS })
    setAuditError('')
    setExportError('')
    setExporting(false)
    setActivePage('audit')
  }

  function handleRefresh() {
    setRefreshKey((current) => current + 1)
  }

  function handleFilterChange(updatedFilters) {
    setFilters(updatedFilters)
    setSkip(0)
    setExportError('')
  }

  function handleResetFilters() {
    setFilters({ ...INITIAL_FILTERS })
    setSkip(0)
    setExportError('')
  }

  function handleNextPage() {
    if (logs.length === PAGE_SIZE) {
      setSkip((current) => current + PAGE_SIZE)
    }
  }

  function handlePreviousPage() {
    setSkip((current) => Math.max(0, current - PAGE_SIZE))
  }

  // Export all audit records matching the active filters
  async function handleExportCsv() {
    setExporting(true)
    setExportError('')

    try {
      const { blob, filename } = await exportAuditLogs(filters)

      const downloadUrl = window.URL.createObjectURL(blob)
      const downloadLink = document.createElement('a')

      downloadLink.href = downloadUrl
      downloadLink.download = filename

      document.body.appendChild(downloadLink)
      downloadLink.click()
      downloadLink.remove()

      window.URL.revokeObjectURL(downloadUrl)
    } catch (error) {
      setExportError(
        error.message || 'Unable to export audit logs.'
      )
    } finally {
      setExporting(false)
    }
  }

  // Authentication verification screen
  if (checkingAuth) {
    return (
      <main className="app-loading">
        <div className="loading-brand">
          <ShieldCheck size={32} />
          <span>
            MiraiDesk<span className="brand-accent">.AI</span>
          </span>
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
          if (
            page === 'audit' ||
            page === 'overview' ||
            page === 'chat'
          ) {
            setActivePage(page)
          }
        }}
        onLogout={handleLogout}
      />

      <main className="dashboard-main">

        {/* AI CHAT PAGE */}
        {activePage === 'chat' ? (
          <>
            <header className="dashboard-header">
              <div>
                <div className="breadcrumb">
                  WORKSPACE <span>/</span> AI CHAT
                </div>

                <h1>AI Chat</h1>

                <p>
                  Talk with your MiraiDesk AI assistant.
                </p>
              </div>
            </header>

            <Chat />
          </>
        ) : (

          /* EXISTING MEMORY AUDIT DASHBOARD */
          <>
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
                  onClick={handleExportCsv}
                  disabled={exporting || !user}
                >
                  <Download
                    size={17}
                    className={exporting ? 'spin' : ''}
                  />
                  {exporting ? 'Exporting...' : 'Export CSV'}
                </button>

                <button
                  type="button"
                  className="refresh-button"
                  onClick={handleRefresh}
                  disabled={loading || analyticsLoading}
                >
                  <RefreshCw
                    size={17}
                    className={
                      loading || analyticsLoading ? 'spin' : ''
                    }
                  />
                  Refresh
                </button>
              </div>
            </header>

            {exportError && (
              <div className="dashboard-error" role="alert">
                <AlertCircle size={18} />
                <span>{exportError}</span>

                <button
                  type="button"
                  onClick={() => setExportError('')}
                >
                  Dismiss
                </button>
              </div>
            )}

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

            <AuditFilters
              filters={filters}
              onChange={handleFilterChange}
              onReset={handleResetFilters}
            />

            {/* Lazy-loaded analytics dashboard */}
            <Suspense
              fallback={
                <div className="analytics-loading">
                  Loading analytics dashboard...
                </div>
              }
            >
              <AuditAnalytics
                analytics={analytics}
                loading={analyticsLoading}
                error={analyticsError}
              />
            </Suspense>

            {auditError && (
              <div className="dashboard-error" role="alert">
                <AlertCircle size={18} />
                <span>{auditError}</span>

                <button
                  type="button"
                  onClick={handleRefresh}
                >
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
          </>
        )}

      </main>
    </div>
  )
}

export default App
