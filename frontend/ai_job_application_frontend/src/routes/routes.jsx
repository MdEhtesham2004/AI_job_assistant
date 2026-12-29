import { Navigate } from 'react-router'

import { AppLayout } from '@/layouts/AppLayout'
import { AuthLayout } from '@/layouts/AuthLayout'
import { SectionLayout } from '@/layouts/SectionLayout'
import AdminUsersPage from '@/pages/admin/AdminUsersPage'
import AnalyticsPage from '@/pages/admin/AnalyticsPage'
import AuditLogPage from '@/pages/admin/AuditLogPage'
import AutomationPipelinePage from '@/pages/AutomationPipelinePage'
import AutomationsOverviewPage from '@/pages/AutomationsOverviewPage'
import DigestPage from '@/pages/DigestPage'
import ImportPage from '@/pages/ImportPage'
import InterviewPage from '@/pages/InterviewPage'
import InterviewPrepPage from '@/pages/InterviewPrepPage'
import InterviewsPage from '@/pages/InterviewsPage'
import SkillsPage from '@/pages/SkillsPage'
import NotificationsPage from '@/pages/NotificationsPage'
import ApplicationDetailPage from '@/pages/ApplicationDetailPage'
import ApplicationsPage from '@/pages/ApplicationsPage'
import AwaitingApprovalPage from '@/pages/AwaitingApprovalPage'
import ChangePasswordPage from '@/pages/ChangePasswordPage'
import ContactsPage from '@/pages/ContactsPage'
import CoverLetterPage from '@/pages/CoverLetterPage'
import ForgotPasswordPage from '@/pages/ForgotPasswordPage'
import HomePage from '@/pages/HomePage'
import JobDetailPage from '@/pages/JobDetailPage'
import JobSearchPage from '@/pages/JobSearchPage'
import JobsPage from '@/pages/JobsPage'
import { PrivacyPage, TermsPage } from '@/pages/LegalPages'
import LoginPage from '@/pages/LoginPage'
import NotFoundPage from '@/pages/NotFoundPage'
import OutboxPage from '@/pages/OutboxPage'
import ProfilePage from '@/pages/ProfilePage'
import RegisterPage from '@/pages/RegisterPage'
import ResetPasswordPage from '@/pages/ResetPasswordPage'
import ResumesPage from '@/pages/ResumesPage'
import ResumeVersionPage from '@/pages/ResumeVersionPage'
import RouteErrorPage from '@/pages/RouteErrorPage'
import SavedSearchesPage from '@/pages/SavedSearchesPage'
import SearchRunPage from '@/pages/SearchRunPage'
import SettingsPage from '@/pages/SettingsPage'
import SystemStatusPage from '@/pages/SystemStatusPage'
import TailoredResumePage from '@/pages/TailoredResumePage'
import TasksPage from '@/pages/TasksPage'

import { GuestOnly, RequireAdmin, RequireApproved, RequireAuth } from './guards'

const admin = (page) => <RequireAdmin>{page}</RequireAdmin>

/** Route table — grows per phase (see Phase 1 §8 page map). */
export const routes = [
  {
    errorElement: <RouteErrorPage />,
    children: [
      // Public for everyone, signed in or not (Google OAuth consent screen links here).
      { path: 'privacy', element: <PrivacyPage /> },
      { path: 'terms', element: <TermsPage /> },
      {
        element: (
          <GuestOnly>
            <AuthLayout />
          </GuestOnly>
        ),
        children: [
          { path: 'login', element: <LoginPage /> },
          { path: 'register', element: <RegisterPage /> },
          { path: 'forgot-password', element: <ForgotPasswordPage /> },
        ],
      },
      // For everyone: the emailed link may open in a browser that is still signed in.
      {
        element: <AuthLayout />,
        children: [{ path: 'reset-password', element: <ResetPasswordPage /> }],
      },
      {
        element: (
          <RequireAuth>
            <AuthLayout />
          </RequireAuth>
        ),
        children: [{ path: 'awaiting-approval', element: <AwaitingApprovalPage /> }],
      },
      {
        element: (
          <RequireAuth>
            <RequireApproved>
              <AppLayout />
            </RequireApproved>
          </RequireAuth>
        ),
        children: [
          { index: true, element: <HomePage /> },
          // Phase 18: one sidebar item per area, its pages as tabs.
          {
            element: <SectionLayout section="jobs" />,
            children: [
              { path: 'jobs', element: <JobsPage /> },
              { path: 'jobs/search', element: <JobSearchPage /> },
            ],
          },
          {
            element: <SectionLayout section="automations" />,
            children: [
              { path: 'automations', element: <AutomationsOverviewPage /> },
              { path: 'automations/searches', element: <SavedSearchesPage /> },
              { path: 'automations/recruiters', element: <SavedSearchesPage kind="linkedin" /> },
              { path: 'automations/pipeline', element: <AutomationPipelinePage /> },
              { path: 'automations/digest', element: <DigestPage /> },
            ],
          },
          // Phase 20: saved searches moved to Automations (old links keep working).
          { path: 'jobs/saved', element: <Navigate to="/automations/searches" replace /> },
          {
            element: <SectionLayout section="prepare" />,
            children: [
              { path: 'interviews', element: <InterviewsPage /> },
              { path: 'skills', element: <SkillsPage /> },
            ],
          },
          {
            element: <SectionLayout section="outreach" />,
            children: [
              { path: 'contacts', element: <ContactsPage /> },
              { path: 'outbox', element: <OutboxPage /> },
            ],
          },
          {
            element: <SectionLayout section="settings" />,
            children: [
              { path: 'profile', element: <ProfilePage /> },
              { path: 'settings', element: <SettingsPage /> },
            ],
          },
          // Scan was removed (Phase 18): its paste form is "Add a job" on Jobs.
          { path: 'jobs/scan', element: <Navigate to="/jobs" replace /> },
          { path: 'jobs/searches/:runId', element: <SearchRunPage /> },
          { path: 'jobs/:jobId', element: <JobDetailPage /> },
          { path: 'jobs/:jobId/tailored', element: <TailoredResumePage /> },
          { path: 'jobs/:jobId/cover-letter', element: <CoverLetterPage /> },
          { path: 'applications', element: <ApplicationsPage /> },
          { path: 'applications/:applicationId', element: <ApplicationDetailPage /> },
          { path: 'resumes', element: <ResumesPage /> },
          { path: 'resumes/:versionId', element: <ResumeVersionPage /> },
          { path: 'tasks', element: <TasksPage /> },
          { path: 'account/password', element: <ChangePasswordPage /> },
          { path: 'notifications', element: <NotificationsPage /> },
          { path: 'jobs/import', element: <ImportPage /> },
          { path: 'jobs/:jobId/prep', element: <InterviewPrepPage /> },
          { path: 'interviews/:interviewId', element: <InterviewPage /> },
          { path: 'admin/users', element: admin(<AdminUsersPage />) },
          { path: 'admin/audit', element: admin(<AuditLogPage />) },
          { path: 'admin/analytics', element: admin(<AnalyticsPage />) },
          { path: 'admin/system', element: admin(<SystemStatusPage />) },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]
