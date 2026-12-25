/**
 * Phase 18: one sidebar item per area; its pages become tabs (no feature removed).
 * `end`: only exact matches count (so /jobs is not active on /jobs/search).
 */
export const SECTIONS = {
  jobs: [
    { to: '/jobs', label: 'My jobs', end: true },
    { to: '/jobs/search', label: 'Find jobs' },
  ],
  // Phase 20: every automation in one place. Phase 24: plain names + an overview.
  automations: [
    { to: '/automations', label: 'Overview', end: true },
    { to: '/automations/searches', label: 'Find jobs automatically' },
    { to: '/automations/recruiters', label: 'Recruiter searches', recruiter: true },
    { to: '/automations/pipeline', label: 'Prepare applications' },
    { to: '/automations/digest', label: 'Daily best matches' },
  ],
  prepare: [
    { to: '/interviews', label: 'Mock interviews', end: true },
    { to: '/skills', label: 'Skill gaps' },
  ],
  outreach: [
    { to: '/contacts', label: 'Contacts' },
    { to: '/outbox', label: 'Outbox' },
  ],
  settings: [
    { to: '/profile', label: 'Profile' },
    { to: '/settings', label: 'Settings' },
  ],
}
