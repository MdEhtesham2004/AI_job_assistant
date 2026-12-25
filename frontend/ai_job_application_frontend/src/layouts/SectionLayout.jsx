import { NavLink, Outlet } from 'react-router'

import { useRecruiterSearchesVisible } from '@/features/jobs/hooks'
import { cn } from '@/lib/utils'

import { SECTIONS } from './sections'

/** Tabs for the pages of one sidebar area (Phase 18); the pages themselves are unchanged. */
export function SectionTabs({ section }) {
  const showRecruiter = useRecruiterSearchesVisible(section === 'automations')
  return (
    <nav
      aria-label="Section"
      className="mb-8 inline-flex max-w-full flex-wrap gap-1 rounded-xl border bg-muted/60 p-1"
    >
      {SECTIONS[section]
        .filter((tab) => !tab.recruiter || showRecruiter)
        .map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              cn(
                'rounded-lg px-3.5 py-1.5 text-sm font-semibold transition-all',
                isActive
                  ? 'bg-card text-foreground shadow-card'
                  : 'text-muted-foreground hover:bg-card/60 hover:text-foreground',
              )
            }
          >
            {tab.label}
          </NavLink>
        ))}
    </nav>
  )
}

/** Parent route: the section's tabs above the page. */
export function SectionLayout({ section }) {
  return (
    <>
      <SectionTabs section={section} />
      <Outlet />
    </>
  )
}
