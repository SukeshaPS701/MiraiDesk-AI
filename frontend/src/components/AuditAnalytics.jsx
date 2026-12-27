
const CHART_COLORS = [
  '#818cf8',
  '#38bdf8',
  '#34d399',
  '#fbbf24',
  '#f87171',
  '#c084fc',
]

function EmptyChart({ message }) {
  return (
    <div className="analytics-empty">
      <div className="analytics-empty-icon">◌</div>
      <p>{message}</p>
    </div>
  )
}

// Lightweight SVG donut chart
function EventDonutChart({ data }) {
  const total = data.reduce(
    (sum, item) => sum + (Number(item.count) || 0),
    0
  )

  const radius = 70
  const circumference = 2 * Math.PI * radius

  // Calculate each segment without mutating variables
  const segments = data.map((item, index) => {
    const count = Math.max(0, Number(item.count) || 0)

    const segmentLength =
      total > 0 ? (count / total) * circumference : 0

    const previousLength = data
      .slice(0, index)
      .reduce((sum, previousItem) => {
        const previousCount = Math.max(
          0,
          Number(previousItem.count) || 0
        )

        return sum + (
          total > 0
            ? (previousCount / total) * circumference
            : 0
        )
      }, 0)

    return {
      ...item,
      count,
      color: CHART_COLORS[index % CHART_COLORS.length],
      dashArray: `${segmentLength} ${circumference - segmentLength}`,
      dashOffset: -previousLength,
    }
  })

  return (
    <div className="analytics-chart">
      <div className="custom-donut-layout">
        <svg
          viewBox="0 0 240 220"
          role="img"
          aria-label="Audit event distribution donut chart"
          className="custom-donut"
        >
          <circle
            cx="120"
            cy="105"
            r={radius}
            fill="none"
            stroke="#293449"
            strokeWidth="28"
          />

          {segments.map((segment, index) => (
            <circle
              key={`${segment.event_type}-${index}`}
              cx="120"
              cy="105"
              r={radius}
              fill="none"
              stroke={segment.color}
              strokeWidth="28"
              strokeDasharray={segment.dashArray}
              strokeDashoffset={segment.dashOffset}
              transform="rotate(-90 120 105)"
              strokeLinecap="butt"
            >
              <title>
                {segment.event_type}: {segment.count}
              </title>
            </circle>
          ))}

          <text
            x="120"
            y="100"
            textAnchor="middle"
            fill="#ffffff"
            fontSize="25"
            fontWeight="700"
          >
            {total.toLocaleString()}
          </text>

          <text
            x="120"
            y="121"
            textAnchor="middle"
            fill="#aab4c6"
            fontSize="11"
          >
            Total events
          </text>
        </svg>

        <div className="custom-chart-legend">
          {segments.map((segment, index) => (
            <div
              className="custom-legend-item"
              key={`${segment.event_type}-legend-${index}`}
            >
              <span
                className="custom-legend-color"
                style={{ backgroundColor: segment.color }}
              />

              <span className="custom-legend-label">
                {segment.event_type}
              </span>

              <strong>
                {segment.count.toLocaleString()}
              </strong>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

// Lightweight SVG status bar chart
function StatusBarChart({ data }) {
  const chartWidth = 500
  const chartHeight = 250

  const padding = {
    top: 20,
    right: 20,
    bottom: 45,
    left: 45,
  }

  const plotWidth =
    chartWidth - padding.left - padding.right

  const plotHeight =
    chartHeight - padding.top - padding.bottom

  const values = data.map(
    (item) => Math.max(0, Number(item.count) || 0)
  )

  const maxValue = Math.max(...values, 1)

  const barWidth = Math.min(
    75,
    (plotWidth / data.length) * 0.5
  )

  const colors = [
    '#818cf8',
    '#38bdf8',
    '#34d399',
    '#fbbf24',
    '#f87171',
  ]

  const gridLines = 4

  return (
    <div className="analytics-chart">
      <svg
        viewBox={`0 0 ${chartWidth} ${chartHeight}`}
        role="img"
        aria-label="Audit status distribution bar chart"
        className="custom-bar-chart"
      >
        {Array.from(
          { length: gridLines + 1 },
          (_, index) => {
            const value =
              (maxValue / gridLines) * index

            const y =
              padding.top +
              plotHeight -
              (value / maxValue) * plotHeight

            return (
              <g key={`grid-${index}`}>
                <line
                  x1={padding.left}
                  y1={y}
                  x2={chartWidth - padding.right}
                  y2={y}
                  stroke="#293449"
                  strokeDasharray="3 3"
                />

                <text
                  x={padding.left - 10}
                  y={y + 4}
                  textAnchor="end"
                  fill="#aab4c6"
                  fontSize="11"
                >
                  {Math.round(value)}
                </text>
              </g>
            )
          }
        )}

        {data.map((item, index) => {
          const value = values[index]

          const barHeight =
            (value / maxValue) * plotHeight

          const slotWidth = plotWidth / data.length

          const x =
            padding.left +
            slotWidth * index +
            (slotWidth - barWidth) / 2

          const y =
            padding.top + plotHeight - barHeight

          const color =
            colors[index % colors.length]

          return (
            <g key={`${item.status}-${index}`}>
              <rect
                x={x}
                y={y}
                width={barWidth}
                height={barHeight}
                rx="6"
                fill={color}
              >
                <title>
                  {item.status}: {value} events
                </title>
              </rect>

              <text
                x={x + barWidth / 2}
                y={Math.max(y - 8, padding.top - 2)}
                textAnchor="middle"
                fill="#ffffff"
                fontSize="12"
                fontWeight="600"
              >
                {value}
              </text>

              <text
                x={x + barWidth / 2}
                y={chartHeight - 15}
                textAnchor="middle"
                fill="#aab4c6"
                fontSize="12"
              >
                {item.status}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

function AuditAnalytics({ analytics, loading, error }) {
  const eventData = analytics?.event_distribution || []
  const statusData = analytics?.status_distribution || []

  const totalEvents = Number(analytics?.total_events) || 0
  const totalDeleted = Number(analytics?.total_deleted) || 0

  return (
    <section className="analytics-section">
      <div className="section-heading">
        <div>
          <h2>Audit analytics</h2>
          <p>
            Insights across all records matching your filters.
          </p>
        </div>

        {loading && (
          <span className="analytics-loading">
            Updating analytics...
          </span>
        )}
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          {error}
        </div>
      )}

      <div className="analytics-summary-grid">
        <article className="analytics-summary-card">
          <span className="analytics-summary-label">
            Total audit events
          </span>

          <strong>{totalEvents.toLocaleString()}</strong>

          <span className="analytics-summary-description">
            All matching audit records
          </span>
        </article>

        <article className="analytics-summary-card">
          <span className="analytics-summary-label">
            Total deleted memories
          </span>

          <strong>{totalDeleted.toLocaleString()}</strong>

          <span className="analytics-summary-description">
            Recorded deletion activity
          </span>
        </article>
      </div>

      <div className="analytics-charts-grid">
        <article className="analytics-chart-card">
          <div className="analytics-chart-heading">
            <div>
              <h3>Event distribution</h3>
              <p>Breakdown by event type</p>
            </div>
          </div>

          {eventData.length > 0 ? (
            <EventDonutChart data={eventData} />
          ) : (
            <EmptyChart
              message="No event data available for the selected filters."
            />
          )}
        </article>

        <article className="analytics-chart-card">
          <div className="analytics-chart-heading">
            <div>
              <h3>Status distribution</h3>
              <p>Breakdown by operation status</p>
            </div>
          </div>

          {statusData.length > 0 ? (
            <StatusBarChart data={statusData} />
          ) : (
            <EmptyChart
              message="No status data available for the selected filters."
            />
          )}
        </article>
      </div>
    </section>
  )
}

export default AuditAnalytics
