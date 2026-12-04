
function StatCard({
  title,
  value,
  description,
  icon: Icon,
  accent = 'blue',
}) {
  return (
    <article className={`stat-card stat-${accent}`}>
      <div className="stat-card-top">
        <span className="stat-title">{title}</span>

        <div className="stat-icon">
          {Icon && <Icon size={20} />}
        </div>
      </div>

      <div className="stat-value">{value}</div>

      <div className="stat-description">
        {description}
      </div>
    </article>
  )
}

export default StatCard
