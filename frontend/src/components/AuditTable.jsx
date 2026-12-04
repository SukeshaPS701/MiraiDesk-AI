
import {
  CheckCircle2,
  XCircle,
  Clock3,
  History,
  LoaderCircle,
  Inbox,
} from 'lucide-react'

const eventLabels = {
  deletion_requested: 'Deletion requested',
  confirmation_rejected: 'Confirmation rejected',
  confirmation_expired: 'Confirmation expired',
  memories_deleted: 'Memories deleted',
  deletion_failed: 'Deletion failed',
}

function formatDate(value) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Unknown date'
  }

  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

function StatusBadge({ status }) {
  const normalizedStatus = status?.toLowerCase()

  const statusConfig = {
    success: {
      label: 'Success',
      icon: CheckCircle2,
      className: 'status-success',
    },
    failed: {
      label: 'Failed',
      icon: XCircle,
      className: 'status-failed',
    },
    expired: {
      label: 'Expired',
      icon: Clock3,
      className: 'status-expired',
    },
  }

  const config = statusConfig[normalizedStatus] || {
    label: status || 'Unknown',
    icon: Clock3,
    className: 'status-unknown',
  }

  const Icon = config.icon

  return (
    <span className={`status-badge ${config.className}`}>
      <Icon size={14} />
      {config.label}
    </span>
  )
}

function AuditTable({ logs = [], loading = false, error = '' }) {
  if (loading) {
    return (
      <div className="audit-state">
        <LoaderCircle size={28} className="spin" />
        <p>Loading audit history...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="audit-state audit-error">
        <XCircle size={28} />
        <p>{error}</p>
      </div>
    )
  }

  return (
    <section className="audit-table-container">
      <div className="audit-table-header">
        <div>
          <h2>Recent activity</h2>
          <p>Track your memory security events.</p>
        </div>

        <div className="audit-record-count">
          <History size={15} />
          {logs.length} records
        </div>
      </div>

      {logs.length === 0 ? (
        <div className="audit-state">
          <Inbox size={32} />
          <h3>No audit activity yet</h3>
          <p>Your memory security events will appear here.</p>
        </div>
      ) : (
        <div className="audit-table-scroll">
          <table className="audit-table">
            <thead>
              <tr>
                <th>EVENT</th>
                <th>STATUS</th>
                <th>DELETED</th>
                <th>DATE & TIME</th>
              </tr>
            </thead>

            <tbody>
              {logs.map((log) => (
                <tr key={log.id}>
                  <td>
                    <div className="audit-event">
                      <div className="audit-event-icon">
                        <History size={17} />
                      </div>

                      <span>
                        {eventLabels[log.event_type] ||
                          log.event_type?.replaceAll('_', ' ') ||
                          'Unknown event'}
                      </span>
                    </div>
                  </td>

                  <td>
                    <StatusBadge status={log.status} />
                  </td>

                  <td>
                    <span className="deleted-count">
                      {log.deleted_count ?? 0}
                    </span>
                  </td>

                  <td>
                    <span className="audit-date">
                      {formatDate(log.created_at)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default AuditTable
