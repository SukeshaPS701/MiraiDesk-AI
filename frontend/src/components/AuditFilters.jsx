
import {
  Search,
  CalendarDays,
  Filter,
  RotateCcw,
} from 'lucide-react'

const eventTypes = [
  {
    value: 'deletion_requested',
    label: 'Deletion requested',
  },
  {
    value: 'confirmation_rejected',
    label: 'Confirmation rejected',
  },
  {
    value: 'confirmation_expired',
    label: 'Confirmation expired',
  },
  {
    value: 'memories_deleted',
    label: 'Memories deleted',
  },
  {
    value: 'deletion_failed',
    label: 'Deletion failed',
  },
]

function AuditFilters({
  filters,
  onChange,
  onReset,
}) {
  function updateFilter(name, value) {
    onChange({
      ...filters,
      [name]: value,
    })
  }

  return (
    <section className="filter-panel">
      <div className="filter-panel-header">
        <div>
          <h2>
            <Filter size={17} />
            Filter audit history
          </h2>
          <p>Find specific memory security events.</p>
        </div>

        <button
          type="button"
          className="filter-reset-button"
          onClick={onReset}
        >
          <RotateCcw size={14} />
          Reset filters
        </button>
      </div>

      <div className="filter-grid">
        <div className="filter-field search-field">
          <label htmlFor="audit-search">
            Search events
          </label>

          <div className="filter-input-wrap">
            <Search size={16} />

            <input
              id="audit-search"
              type="search"
              placeholder="Search event types..."
              value={filters.search}
              onChange={(event) =>
                updateFilter('search', event.target.value)
              }
            />
          </div>
        </div>

        <div className="filter-field">
          <label htmlFor="audit-start-date">
            <CalendarDays size={14} />
            Start date
          </label>

          <input
            id="audit-start-date"
            type="date"
            value={filters.start_date}
            max={filters.end_date || undefined}
            onChange={(event) =>
              updateFilter('start_date', event.target.value)
            }
          />
        </div>

        <div className="filter-field">
          <label htmlFor="audit-end-date">
            <CalendarDays size={14} />
            End date
          </label>

          <input
            id="audit-end-date"
            type="date"
            value={filters.end_date}
            min={filters.start_date || undefined}
            onChange={(event) =>
              updateFilter('end_date', event.target.value)
            }
          />
        </div>

        <div className="filter-field">
          <label htmlFor="audit-event-type">
            Event type
          </label>

          <select
            id="audit-event-type"
            value={filters.event_type}
            onChange={(event) =>
              updateFilter('event_type', event.target.value)
            }
          >
            <option value="">All event types</option>

            {eventTypes.map((event) => (
              <option
                key={event.value}
                value={event.value}
              >
                {event.label}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <label htmlFor="audit-status">
            Status
          </label>

          <select
            id="audit-status"
            value={filters.status}
            onChange={(event) =>
              updateFilter('status', event.target.value)
            }
          >
            <option value="">All statuses</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
            <option value="expired">Expired</option>D
          </select>
        </div>
      </div>
    </section>
  )
}

export default AuditFilters
