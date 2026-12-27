import {
  ShieldCheck,
  LayoutDashboard,
  History,
  MessageCircle,
  Settings,
  LogOut,
  LockKeyhole,
  ChevronRight,
} from 'lucide-react'

function Sidebar({
  user,
  activePage = 'audit',
  onNavigate,
  onLogout,
}) {
  const navigation = [
    {
      id: 'overview',
      label: 'Overview',
      icon: LayoutDashboard,
    },
    {
      id: 'chat',
      label: 'AI Chat',
      icon: MessageCircle,
    },
    {
      id: 'audit',
      label: 'Memory Audit',
      icon: History,
    },
  ]

  const username = user?.username || 'User'
  const email = user?.email || ''

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">
          <ShieldCheck size={25} />
        </div>

        <div className="sidebar-brand-text">
          <span>
            MiraiDesk<span className="brand-accent">.AI</span>
          </span>
          <small>INTELLIGENT WORKSPACE</small>
        </div>
      </div>

      <div className="sidebar-section">
        <span className="sidebar-label">WORKSPACE</span>

        <nav className="sidebar-nav">
          {navigation.map((item) => {
            const Icon = item.icon
            const isActive = activePage === item.id

            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${isActive ? 'active' : ''}`}
                onClick={() => onNavigate?.(item.id)}
              >
                <Icon size={19} />
                <span>{item.label}</span>

                {isActive && <ChevronRight size={16} />}
              </button>
            )
          })}
        </nav>
      </div>

      <div className="sidebar-bottom">
        <div className="security-card">
          <div className="security-card-icon">
            <LockKeyhole size={18} />
          </div>

          <div>
            <strong>Security active</strong>
            <span>Your workspace is protected</span>
          </div>

          <span className="security-dot" />
        </div>

        <button
          type="button"
          className="sidebar-settings"
          onClick={() => onNavigate?.('settings')}
        >
          <Settings size={18} />
          <span>Settings</span>
        </button>

        <div className="sidebar-profile">
          <div className="profile-avatar">
            {username.charAt(0).toUpperCase()}
          </div>

          <div className="profile-details">
            <strong>{username}</strong>
            <span>{email}</span>
          </div>

          <button
            type="button"
            className="logout-button"
            onClick={onLogout}
            aria-label="Log out"
            title="Log out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar