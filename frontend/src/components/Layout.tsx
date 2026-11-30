import { Building2, IdCard, LogOut, Share2, ShieldCheck } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth'

const ITEM = 'flex flex-1 flex-col items-center gap-0.5 py-2.5 text-[11px] transition-colors'

export function Layout() {
  const { username, isAdmin, signOut } = useAuth()
  const items = [
    { to: '/', label: 'Hồ sơ', Icon: IdCard, end: true },
    { to: '/share', label: 'Chia sẻ', Icon: Share2 },
    { to: '/org', label: 'Tổ chức', Icon: Building2 },
    ...(isAdmin ? [{ to: '/admin', label: 'Quản trị', Icon: ShieldCheck }] : []),
  ]
  return (
    <div className="mx-auto min-h-dvh w-full max-w-lg px-4 pb-28 pt-3">
      <header className="flex items-center justify-between py-1 text-sm">
        <span className="font-medium">Danhfolio</span>
        <button
          type="button"
          onClick={signOut}
          className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-muted hover:bg-white/5 hover:text-white"
          aria-label={`Đăng xuất ${username}`}
        >
          {username}
          <LogOut size={16} aria-hidden="true" />
        </button>
      </header>
      <main className="mt-2">
        <Outlet />
      </main>
      <nav
        aria-label="Điều hướng chính"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-bg/95 backdrop-blur"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
      >
        <div className="mx-auto flex max-w-lg">
          {items.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => `${ITEM} ${isActive ? 'text-brand' : 'text-muted hover:text-white'}`}
            >
              <Icon size={22} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  )
}
