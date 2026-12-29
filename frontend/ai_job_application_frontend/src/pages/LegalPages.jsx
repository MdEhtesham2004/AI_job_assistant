import { Link } from 'react-router'

import { BrandMark } from '@/layouts/BrandMark'

/**
 * Public Privacy Policy and Terms (needed to publish the Google OAuth app for Gmail).
 * Every statement must match what the code does: update this page when data handling changes.
 */

// Shown as the contact address on both pages. Must be a mailbox you read.
export const CONTACT_EMAIL = 'ehteshammd089@gmail.com'
const UPDATED = '24 December 2026'

function LegalLayout({ title, children }) {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b">
        <div className="mx-auto flex h-16 max-w-3xl items-center px-5 sm:px-8">
          <Link to="/" className="rounded-lg" aria-label="FindMyJobs home">
            <BrandMark />
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-5 py-12 sm:px-8">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-muted-foreground">Last updated: {UPDATED}</p>
        <div className="mt-8 space-y-8 leading-relaxed [&_h2]:mb-3 [&_h2]:text-xl [&_h2]:font-semibold [&_li]:mt-1.5 [&_ul]:list-disc [&_ul]:pl-6 [&_a]:font-medium [&_a]:text-primary [&_a]:underline">
          {children}
        </div>
      </main>
      <footer className="border-t">
        <nav
          className="mx-auto flex max-w-3xl flex-wrap gap-x-6 gap-y-2 px-5 py-8 text-sm font-semibold sm:px-8"
          aria-label="Legal"
        >
          <Link to="/" className="hover:text-primary">
            Home
          </Link>
          <Link to="/privacy" className="hover:text-primary">
            Privacy Policy
          </Link>
          <Link to="/terms" className="hover:text-primary">
            Terms of Service
          </Link>
          <span className="text-muted-foreground">© {new Date().getFullYear()} FindMyJobs</span>
        </nav>
      </footer>
    </div>
  )
}

const contact = <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>

export function PrivacyPage() {
  return (
    <LegalLayout title="Privacy Policy">
      <p>
        FindMyJobs (&quot;we&quot;, &quot;the app&quot;, at findmyjobs.online) is a job-search
        assistant. This policy explains what data the app stores, why, who it is shared with, and
        how you can export or delete it.
      </p>

      <section>
        <h2>What we store</h2>
        <ul>
          <li>
            Your account: name, email address and a hashed password (never the password itself).
          </li>
          <li>
            What you add or create in the app: resumes and their versions, jobs and job
            descriptions, applications, cover letters, contacts, saved searches, interview practice
            transcripts and notes.
          </li>
          <li>
            Mock interviews: the transcript text only. Audio is streamed to the voice service during
            the session and is not stored by us.
          </li>
          <li>
            If you connect Gmail: your Gmail address, the access tokens Google gives us (stored
            encrypted), the emails the app sends for you, and the replies it reads (see below).
          </li>
          <li>
            Public job listings and public LinkedIn hiring posts the app fetches are kept in a
            shared catalog, so a similar search by another user can be answered without fetching
            them again. Addresses found in those public posts may be offered to other users for
            their own approval. Your resumes, contacts you add yourself, approvals, emails and notes
            are never shared.
          </li>
          <li>
            Technical data: a sign-in cookie that keeps you logged in, and server logs (such as IP
            address and request times) used for security and troubleshooting.
          </li>
        </ul>
      </section>

      <section>
        <h2>Gmail and Google user data</h2>
        <p>
          Connecting Gmail is optional. If you connect it, the app asks Google for two permissions:
        </p>
        <ul>
          <li>
            <b>Send email</b> (<code>gmail.send</code>): to send the application and outreach emails
            you write or approve in the app, and follow-ups you approve. The app never sends an
            email without your approval.
          </li>
          <li>
            <b>Read email</b> (<code>gmail.readonly</code>): to detect replies and bounces in the
            email threads the app itself started, so it can update your application status. The app
            does not search, read or store other emails in your mailbox.
          </li>
        </ul>
        <p>
          To classify a reply (for example interview invitation or rejection), its text and the
          email it answers are sent to our AI provider (listed below). We do not use Gmail data for
          advertising, we do not sell it, and we do not use it to train AI models.
        </p>
        <p>
          FindMyJobs&apos;s use and transfer of information received from Google APIs to any other
          app will adhere to the{' '}
          <a href="https://developers.google.com/terms/api-services-user-data-policy">
            Google API Services User Data Policy
          </a>
          , including the Limited Use requirements.
        </p>
        <p>
          You can disconnect Gmail at any time in <b>Settings</b>: the app then revokes its access
          at Google and deletes the tokens. You can also remove access from your{' '}
          <a href="https://myaccount.google.com/permissions">Google Account permissions</a> page.
        </p>
      </section>

      <section>
        <h2>Why we use your data</h2>
        <p>
          Only to provide the app&apos;s features to you: finding and scoring jobs, tailoring
          resumes and cover letters, sending the emails you approve, tracking replies, interview
          practice, and keeping your account secure. We do not show ads and we do not sell or rent
          personal data.
        </p>
      </section>

      <section>
        <h2>Services we share data with</h2>
        <p>Only what each service needs to perform its task for you:</p>
        <ul>
          <li>
            <b>OpenAI</b> and <b>Google Gemini</b>: AI features (job scoring, resume and cover
            letter writing, reply classification) and the voice interviewer. They receive the text
            or audio needed for the request.
          </li>
          <li>
            <b>Google (Gmail API)</b>: sending emails and reading replies, if you connect Gmail.
          </li>
          <li>
            <b>JSearch (RapidAPI)</b> and <b>Apify</b>: job search and public LinkedIn posts for
            finding jobs and contacts. They receive your search terms, not your personal data.
          </li>
          <li>
            <b>Public company job boards</b> (Greenhouse, Lever): we read open jobs from them once a
            day. They receive nothing about you.
          </li>
          <li>
            <b>Oracle Cloud</b> (servers and database) and <b>Vercel</b> (website hosting): they
            host the app.
          </li>
        </ul>
        <p>We may also disclose data if the law requires it.</p>
      </section>

      <section>
        <h2>Security</h2>
        <p>
          All traffic uses HTTPS. Passwords are hashed and Gmail tokens are encrypted at rest.
          Access to the servers is restricted. No system is perfectly secure, but we work to protect
          your data.
        </p>
      </section>

      <section>
        <h2>How long we keep data, and your choices</h2>
        <ul>
          <li>We keep your data while your account exists.</li>
          <li>
            <b>Export</b>: download all your data (as a ZIP file) from your <b>Profile</b> page.
          </li>
          <li>
            <b>Delete</b>: delete your account from your <b>Profile</b> page. This permanently
            removes your data and files and revokes Gmail access. Copies in daily database backups
            are deleted automatically after 14 days.
          </li>
        </ul>
      </section>

      <section>
        <h2>Children</h2>
        <p>The app is not intended for anyone under 16.</p>
      </section>

      <section>
        <h2>Changes and contact</h2>
        <p>
          We will update this page when the app&apos;s data handling changes; the date at the top
          shows the latest version. Questions or requests: {contact}.
        </p>
      </section>
    </LegalLayout>
  )
}

export function TermsPage() {
  return (
    <LegalLayout title="Terms of Service">
      <p>
        These terms apply to your use of FindMyJobs at findmyjobs.online. By creating an account you
        accept them. If you do not agree, please do not use the app.
      </p>

      <section>
        <h2>Your account</h2>
        <ul>
          <li>Give accurate information and keep your password secret.</li>
          <li>New accounts may need approval by an administrator before they can use the app.</li>
          <li>You are responsible for what happens under your account.</li>
        </ul>
      </section>

      <section>
        <h2>Acceptable use</h2>
        <ul>
          <li>
            Use the app only for your own job search. Do not send spam, unsolicited bulk email or
            misleading messages through it.
          </li>
          <li>Follow the law and the rules of the services you connect (for example Gmail).</li>
          <li>Do not try to break, overload or gain unauthorised access to the app.</li>
        </ul>
        <p>We may suspend or close accounts that break these rules.</p>
      </section>

      <section>
        <h2>Your content and emails</h2>
        <p>
          You own what you upload and create. You give us permission to process it only to provide
          the app to you, as described in the <Link to="/privacy">Privacy Policy</Link>. Emails are
          sent from your own Gmail account, only after you approve them, and you are responsible for
          their content and recipients.
        </p>
      </section>

      <section>
        <h2>AI-generated content</h2>
        <p>
          Scores, resumes, cover letters, replies and interview feedback are generated with AI and
          can be wrong or incomplete. Review everything before you use or send it. The app does not
          guarantee interviews, offers or any job outcome.
        </p>
      </section>

      <section>
        <h2>Third-party services</h2>
        <p>
          Job listings and contacts come from third-party sources and may be outdated or inaccurate.
          Those services have their own terms.
        </p>
      </section>

      <section>
        <h2>Availability and liability</h2>
        <p>
          The app is provided &quot;as is&quot;, without warranties. We may change, pause or end
          features or the service at any time. To the extent the law allows, we are not liable for
          indirect or consequential losses, or for lost data or opportunities, arising from use of
          the app.
        </p>
      </section>

      <section>
        <h2>Ending your use</h2>
        <p>
          You can stop at any time and delete your account from your <b>Profile</b> page.
        </p>
      </section>

      <section>
        <h2>Changes and contact</h2>
        <p>
          We may update these terms; the date at the top shows the latest version. Continuing to use
          the app after a change means you accept it. Questions: {contact}.
        </p>
      </section>
    </LegalLayout>
  )
}
