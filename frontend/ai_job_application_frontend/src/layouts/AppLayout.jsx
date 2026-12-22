import { Menu, Moon, Sun, X } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'

import { useAuth } from '@/auth/useAuth'
import { Button } from '@/components/ui/button'
import { useSettings } from '@/features/account/hooks'
import { useUserCounts } from '@/features/admin/hooks'
import { NotificationBell } from '@/features/notifications/NotificationBell'
import { useGmailStatus } from '@/features/outreach/hooks'
import { cn } from '@/lib/utils'
import { useTheme } from '@/theme/useTheme'

import { BrandMark } from './BrandMark'
import { navigation } from './navigation'
import { UserMenu } from './UserMenu'

function SidebarNav({ onNavigate }) {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const counts = useUserCounts({ enabled: isAdmin })
  const badges = { pendingUsers: counts.data?.pending ?? 0 }
  const { pathname } = useLocation()
  // Phase 18: Outreach (Contacts, Outbox) only once Gmail or LinkedIn posts are in use.
  const settings = useSettings().data
  const gmail = useGmailStatus().data
  const show = {
    outreach: Boolean(settings?.linkedin_source_enabled || gmail?.connected),
  }
  const onAlso = (also = []) =>
    also.some((path) => pathname === path || pathname.startsWith(`${path}/`))

  return (
    <nav className="flex flex-col gap-6 px-3 py-2" aria-label="Main">
      {navigation
        .filter((section) => !section.adminOnly || isAdmin)
        .map((section, index) => (
          <div key={section.title ?? index} className="flex flex-col gap-0.5">
            {section.title && (
              <p className="px-3 pb-1.5 text-caption font-semibold uppercase tracking-wider text-muted-foreground">
                {section.title}
              </p>
            )}
            {section.items
              .filter((item) => !item.when || show[item.when])
              .map(({ to, label, icon: Icon, end, badge, also }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      'group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                      isActive || onAlso(also)
                        ? 'bg-accent text-accent-foreground'
                        : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                    )
                  }
                >
                  <Icon className="size-4.5 shrink-0" aria-hidden="true" />
                  <span className="flex-1">{label}</span>
                  {badge && badges[badge] > 0 && (
                    <span
                      className="tabular rounded-full bg-warning/15 px-2 text-xs font-semibold text-warning"
                      aria-label={`${badges[badge]} pending`}
                    >
                      {badges[badge]}
                    </span>
                  )}
                </NavLink>
              ))}
          </div>
        ))}
    </nav>
  )
}

function Brand() {
  return (
    <div className="flex h-16 items-center px-5">
      <BrandMark />
    </div>
  )
}

export function AppLayout() {
  const { theme, toggleTheme } = useTheme()
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="flex min-h-screen">
      {/* Desktop sidebar */}
      <div className="hidden w-64 shrink-0 border-r bg-sidebar md:block">
        <aside className="sticky top-0 h-screen overflow-y-auto">
          <Brand />
          <SidebarNav />
        </aside>
      </div>

      {/* Mobile sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div
            className="absolute inset-0 bg-overlay backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="absolute inset-y-0 left-0 w-72 overflow-y-auto border-r bg-sidebar shadow-overlay">
            <Brand />
            <SidebarNav onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b bg-background/80 px-4 backdrop-blur-md md:px-8">
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            onClick={() => setMobileOpen((open) => !open)}
            aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
          >
            {mobileOpen ? <X /> : <Menu />}
          </Button>
          <BrandMark className="ml-2 md:hidden" />
          <div className="ml-auto flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {theme === 'dark' ? <Sun /> : <Moon />}
            </Button>
            <NotificationBell />
            <UserMenu />
          </div>
        </header>

        <main className="flex-1 px-4 pb-16 pt-8 md:px-10">
          <div className="mx-auto w-full max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
