import {
  ArrowRight,
  Check,
  ChevronDown,
  FileCheck2,
  FileText,
  Mail,
  MessageSquareReply,
  Mic,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Target,
  Wallet,
} from 'lucide-react'
import { Link } from 'react-router'

import { BrandMark } from '@/layouts/BrandMark'
import { cn } from '@/lib/utils'

/**
 * The public page at the domain root for visitors who are not signed in.
 * Every claim here maps to a feature that exists in the app. Product pictures are built
 * from the app's own visual language and labelled as examples — no invented numbers.
 */

// ---------- content ----------

const NAV = [
  ['Features', '#features'],
  ['How it works', '#how'],
  ['Questions', '#faq'],
]

const EXAMPLE_JOBS = [
  {
    score: 86,
    tone: 'text-success',
    title: 'Data Scientist',
    meta: 'Remote · posted today',
    note: 'Apply with your resume',
  },
  {
    score: 79,
    tone: 'text-success',
    title: 'Machine Learning Engineer',
    meta: 'Bengaluru · posted yesterday',
    note: 'Tailored resume ready',
    draft: true,
  },
  {
    score: 64,
    tone: 'text-warning',
    title: 'Analytics Engineer',
    meta: 'Hyderabad · 3 days ago',
    note: 'Weak match',
  },
  {
    score: 38,
    tone: 'text-destructive',
    title: 'Senior Data Engineer',
    meta: 'Pune · last week',
    note: 'Skipped for you',
  },
]

/** The feature index, by stage of a job search. */
const FEATURES = [
  {
    stage: 'Find jobs',
    icon: Search,
    items: [
      [
        'Job search across popular job boards',
        'Filter by role, place, experience, remote and date posted.',
      ],
      [
        'Scheduled searches',
        'Your searches run by themselves every day and tell you only about new jobs.',
      ],
      [
        'Recruiters from hiring posts',
        'Public LinkedIn posts that ask for resumes become jobs with the recruiter’s email — and the post as proof.',
      ],
      [
        'Add any job',
        'Paste a job description from anywhere, or import a spreadsheet of jobs you already track.',
      ],
    ],
  },
  {
    stage: 'Choose the right ones',
    icon: Target,
    items: [
      [
        'Match score from 0 to 100',
        'Every job is compared with your resume across skills, experience, technology, education and location.',
      ],
      [
        'A clear recommendation',
        'Apply as you are, tailor your resume first, or skip — with the reasons spelled out.',
      ],
      ['Daily digest', 'Your best new matches each morning, in the app and by email.'],
      [
        'Skill gaps',
        'The skills your target jobs keep asking for that your resume doesn’t show yet.',
      ],
    ],
  },
  {
    stage: 'Get your resume ready',
    icon: FileText,
    items: [
      ['ATS check', 'How well applicant-tracking systems read your resume, and what to fix.'],
      [
        'Improved resume',
        'A cleaner version of your resume, plus a LinkedIn summary written from it.',
      ],
      [
        'Tailored resume per job',
        'Reordered and reworded for each job — only from facts already in your resume.',
      ],
      [
        'Cover letters',
        'Written for the job and the recruiter, checked against your resume, ready as PDF.',
      ],
    ],
  },
  {
    stage: 'Apply',
    icon: Send,
    items: [
      [
        'Emails from your own Gmail',
        'Applications go out from your address with your resume and cover letter attached.',
      ],
      [
        'Approve before anything is sent',
        'Every draft waits in your outbox; edit it, approve it, or reject it.',
      ],
      [
        'Apply pipeline',
        'Prepares applications for every job with an approved recruiter — on a click or daily.',
      ],
      [
        'Screening answers',
        'Answers to the usual application-form questions, written from your resume.',
      ],
      [
        'Safe sending',
        'Daily limits, gaps between emails, address checks and a do-not-contact list.',
      ],
    ],
  },
  {
    stage: 'Follow up',
    icon: MessageSquareReply,
    items: [
      [
        'Replies read for you',
        'Interview invitations, rejections and questions are recognised and update your board.',
      ],
      [
        'Polite follow-ups',
        'A follow-up drafted after the number of days you choose — cancelled if they reply.',
      ],
      [
        'Applications board',
        'Every application from to-do to offer, with notes and a full history.',
      ],
      ['What’s working', 'Response rates by job source and by resume version, and exports to CSV.'],
    ],
  },
  {
    stage: 'Win the interview',
    icon: Mic,
    items: [
      [
        'Interview prep pack',
        'Likely questions, your own stories in STAR form, honest answers to gaps and questions to ask.',
      ],
      [
        'AI mock interview',
        'A short voice interview for the job you applied to, with a scored report afterwards.',
      ],
    ],
  },
]

const STEPS = [
  ['Upload your resume', 'It’s read once and becomes the source for everything that follows.'],
  ['Bring jobs in', 'Search, schedule searches, or let hiring posts bring recruiters to you.'],
  ['See what fits', 'Every job gets a match score, so the good ones rise to the top.'],
  [
    'Approve the drafts',
    'Tailored resume, cover letter and email are prepared; you approve each one.',
  ],
  ['Follow through', 'Replies, follow-ups and interview practice are handled in the same place.'],
]

const CONTROL = [
  [
    ShieldCheck,
    'Nothing is sent without you',
    'Drafts wait in your outbox until you approve them.',
  ],
  [
    FileCheck2,
    'Only your own facts',
    'Documents are written from your resume; anything it can’t back up is left out.',
  ],
  [Mail, 'Your Gmail, your sender', 'Replies come straight to your inbox, not to us.'],
  [
    Wallet,
    'Costs stay small',
    'Searches are shared and cached, and paid lookups have monthly limits.',
  ],
]

const FAQ = [
  [
    'Will it send emails on its own?',
    'No. Every email — first application or follow-up — waits in your outbox until you approve it.',
  ],
  [
    'Do I need a Gmail account?',
    'Only to send applications by email. Searching, scoring, resumes, cover letters and interview practice work without it.',
  ],
  [
    'Where do the jobs come from?',
    'From job-board search, from public LinkedIn hiring posts, and from jobs you paste or import yourself.',
  ],
  [
    'Will it make things up on my resume?',
    'No. Tailored resumes and cover letters are checked against your resume, and claims it can’t find are removed.',
  ],
  [
    'Why does my account need approval?',
    'New accounts are reviewed so the service stays fast and costs stay under control. You’ll see a waiting page until then.',
  ],
  ['Can I use it on my phone?', 'Yes — every page works on a phone, including approving drafts.'],
]

// ---------- pieces ----------

const TONE_TILE = {
  'text-success': 'bg-success/10 text-success ring-success/20',
  'text-warning': 'bg-warning/10 text-warning ring-warning/20',
  'text-destructive': 'bg-destructive/10 text-destructive ring-destructive/20',
}

function Cta({ to, children, quiet = false, className }) {
  const style = cn(
    'inline-flex h-12 cursor-pointer items-center gap-2 rounded-xl px-6 text-base font-semibold transition-all active:translate-y-px',
    quiet
      ? 'border bg-card shadow-card hover:border-primary/40 hover:bg-accent'
      : 'bg-primary text-primary-foreground shadow-raised hover:bg-primary/90',
    className,
  )
  // In-page anchors are plain links; app pages use the router.
  return to.startsWith('#') ? (
    <a href={to} className={style}>
      {children}
    </a>
  ) : (
    <Link to={to} className={style}>
      {children}
    </Link>
  )
}

function Eyebrow({ children }) {
  return (
    <p className="inline-flex items-center gap-2 rounded-full border bg-card px-3 py-1 text-sm font-semibold text-accent-foreground shadow-card">
      <Sparkles className="size-4" aria-hidden="true" />
      {children}
    </p>
  )
}

function SectionTitle({ id, eyebrow, children, intro, center = false }) {
  return (
    <div className={cn('max-w-[42rem]', center && 'mx-auto text-center')}>
      {eyebrow && (
        <p className="text-sm font-bold uppercase tracking-wider text-primary">{eyebrow}</p>
      )}
      <h2 id={id} className="mt-2 text-h2 font-extrabold sm:text-h1">
        {children}
      </h2>
      {intro && <p className="mt-4 text-h3 font-normal text-muted-foreground">{intro}</p>}
    </div>
  )
}

/** A soft brand-coloured glow behind a picture or section (decorative). */
function Glow({ className }) {
  return (
    <span
      aria-hidden="true"
      className={cn('bg-brand absolute -z-10 rounded-full opacity-20 blur-3xl', className)}
    />
  )
}

function Frame({ className, children, ...props }) {
  return (
    <figure className={cn('rounded-2xl border bg-card shadow-raised', className)} {...props}>
      {children}
    </figure>
  )
}

/** Hero picture: the ranked list, with an email draft laid over it. */
function HeroPicture() {
  return (
    <div className="relative isolate pb-32 sm:pb-20">
      <Glow className="-right-10 top-6 size-80" />
      <Frame>
        <figcaption className="flex items-center justify-between border-b px-5 py-3.5 text-sm">
          <span className="font-bold">Your matches this morning</span>
          <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-semibold text-muted-foreground">
            Example
          </span>
        </figcaption>
        <ol className="p-2">
          {EXAMPLE_JOBS.map((job) => (
            <li
              key={job.title}
              className={cn(
                'grid grid-cols-[3rem_minmax(0,1fr)] items-center gap-x-4 rounded-xl px-3 py-3',
                job.draft && 'bg-accent',
              )}
            >
              <span
                className={cn(
                  'tabular grid size-12 place-items-center rounded-xl text-h3 font-extrabold ring-1 ring-inset',
                  TONE_TILE[job.tone],
                )}
              >
                {job.score}
              </span>
              <span className="min-w-0">
                <span className="block truncate font-bold">{job.title}</span>
                <span className="block truncate text-sm text-muted-foreground">{job.meta}</span>
                <span
                  className={cn(
                    'block text-xs font-semibold',
                    job.draft ? 'text-accent-foreground' : job.tone,
                  )}
                >
                  {job.note}
                </span>
              </span>
            </li>
          ))}
        </ol>
      </Frame>
      <div
        aria-hidden="true"
        className="absolute bottom-0 right-0 w-[88%] rounded-2xl border bg-card p-4 text-sm shadow-overlay sm:-right-6 sm:w-[78%]"
      >
        <p className="text-xs text-muted-foreground">To: priya.hr@… · Machine Learning Engineer</p>
        <p className="mt-1.5 font-bold">Application for Machine Learning Engineer</p>
        <p className="mt-1 line-clamp-2 text-muted-foreground">
          Dear Priya, I saw your post about the ML Engineer role and I’d like to apply. My resume
          and cover letter are attached…
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-muted px-2 py-0.5 text-xs font-medium">Resume.pdf</span>
          <span className="rounded-md bg-muted px-2 py-0.5 text-xs font-medium">
            Cover Letter.pdf
          </span>
          <span className="ml-auto rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            Approve &amp; send
          </span>
        </div>
      </div>
    </div>
  )
}

const BREAKDOWN = [
  ['Skills', 84],
  ['Experience', 72],
  ['Technology', 90],
  ['Education', 100],
  ['Location', 60],
]

function ScorePicture() {
  return (
    <Frame className="p-6" aria-label="Example match score">
      <div className="flex items-center gap-4">
        <span className="tabular grid size-20 shrink-0 place-items-center rounded-2xl bg-success/10 text-h1 font-extrabold text-success ring-1 ring-inset ring-success/20">
          79
        </span>
        <span>
          <span className="block font-bold">Tailor your resume first</span>
          <span className="block text-sm text-muted-foreground">
            Machine Learning Engineer · Example
          </span>
        </span>
      </div>
      <dl className="mt-6 space-y-3">
        {BREAKDOWN.map(([label, value]) => (
          <div
            key={label}
            className="grid grid-cols-[6.5rem_minmax(0,1fr)_2.5rem] items-center gap-3 text-sm"
          >
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="h-2 rounded-full bg-muted">
              <span className="bg-brand block h-full rounded-full" style={{ width: `${value}%` }} />
            </dd>
            <dd className="tabular text-right font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-5 rounded-xl bg-muted px-4 py-3 text-sm text-muted-foreground">
        Missing: <span className="font-semibold text-foreground">MLOps, Kubernetes</span> — shown in
        your skill gaps.
      </p>
    </Frame>
  )
}

function OutboxPicture() {
  return (
    <Frame aria-label="Example outbox">
      <figcaption className="flex flex-wrap gap-1 border-b p-2 text-sm font-semibold">
        <span className="rounded-lg bg-accent px-3 py-1.5 text-accent-foreground">
          Ready for approval 3
        </span>
        <span className="px-3 py-1.5 text-muted-foreground">Scheduled 1</span>
        <span className="px-3 py-1.5 text-muted-foreground">Sent 12</span>
      </figcaption>
      <div className="p-2">
        {[
          ['Data Scientist', 'hiring@northwind…', 'Approved contact'],
          ['ML Engineer', 'priya.hr@…', 'New contact from a LinkedIn post'],
          ['Analytics Engineer', 'talent@contoso…', 'Follow-up, day 7'],
        ].map(([title, to, note]) => (
          <div key={title} className="flex items-center gap-4 rounded-xl px-3 py-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-accent-foreground">
              <Mail className="size-4.5" aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-bold">{title}</span>
              <span className="block truncate text-sm text-muted-foreground">
                {to} · {note}
              </span>
            </span>
            <span className="shrink-0 rounded-lg border bg-card px-3 py-1.5 text-xs font-semibold shadow-card">
              Review
            </span>
          </div>
        ))}
      </div>
      <p className="border-t px-5 py-3 text-xs text-muted-foreground">
        Sent today 4 of 25 · at least 90 seconds between emails
      </p>
    </Frame>
  )
}

function InterviewPicture() {
  return (
    <Frame className="p-6" aria-label="Example mock interview report">
      <div className="flex items-center gap-3">
        <span className="bg-brand grid size-11 shrink-0 place-items-center rounded-xl text-white">
          <Mic className="size-5" aria-hidden="true" />
        </span>
        <span className="min-w-0">
          <span className="block font-bold">Mock interview · 6 minutes</span>
          <span className="block text-sm text-muted-foreground">
            Data Scientist · first round · Example
          </span>
        </span>
        <span className="tabular ml-auto grid size-14 place-items-center rounded-xl bg-warning/10 text-h2 font-extrabold text-warning ring-1 ring-inset ring-warning/20">
          71
        </span>
      </div>
      <ul className="mt-5 space-y-2.5 border-t pt-5 text-sm">
        {[
          'Clear answer on your churn-model project',
          'Give numbers when you describe impact',
          'Prepare a question about the team’s data stack',
        ].map((line, index) => (
          <li key={line} className="flex gap-2.5">
            <span
              className={cn(
                'grid size-5 shrink-0 place-items-center rounded-full',
                index === 0 ? 'bg-success/15 text-success' : 'bg-muted text-muted-foreground',
              )}
            >
              <Check className="size-3.5" aria-hidden="true" />
            </span>
            {line}
          </li>
        ))}
      </ul>
    </Frame>
  )
}

function Spotlight({ eyebrow, title, text, points, picture, flip = false }) {
  return (
    <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-2 lg:gap-20 [&>*]:min-w-0">
      <div className={cn(flip && 'lg:order-2')}>
        <p className="text-sm font-bold uppercase tracking-wider text-primary">{eyebrow}</p>
        <h3 className="mt-2 text-h2 font-extrabold">{title}</h3>
        <p className="mt-4 max-w-[34rem] text-h3 font-normal text-muted-foreground">{text}</p>
        <ul className="mt-6 space-y-3">
          {points.map((point) => (
            <li key={point} className="flex gap-3 text-base">
              <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground">
                <Check className="size-4" aria-hidden="true" />
              </span>
              {point}
            </li>
          ))}
        </ul>
      </div>
      <div className={cn('relative isolate', flip && 'lg:order-1')}>
        <Glow className={cn('top-10 size-72', flip ? '-left-10' : '-right-10')} />
        {picture}
      </div>
    </div>
  )
}

// ---------- page ----------

export default function LandingPage() {
  return (
    <div className="min-h-screen overflow-x-clip bg-background text-foreground">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-card focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-30 border-b bg-background/75 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-8 px-5 sm:px-8">
          <Link to="/" className="rounded-lg" aria-label="FindMyJobs home">
            <BrandMark />
          </Link>
          <nav
            className="hidden gap-7 text-sm font-semibold text-muted-foreground md:flex"
            aria-label="Sections"
          >
            {NAV.map(([label, href]) => (
              <a key={href} href={href} className="transition-colors hover:text-foreground">
                {label}
              </a>
            ))}
          </nav>
          <nav
            className="ml-auto flex items-center gap-2 text-sm font-semibold"
            aria-label="Account"
          >
            <Link to="/login" className="rounded-lg px-3 py-2 transition-colors hover:bg-muted">
              Sign in
            </Link>
            <Link
              to="/register"
              className="rounded-lg bg-primary px-4 py-2 text-primary-foreground shadow-card transition-colors hover:bg-primary/90"
            >
              Create account
            </Link>
          </nav>
        </div>
      </header>

      <main id="main">
        {/* Hero */}
        <section className="relative isolate">
          <Glow className="-top-40 left-1/2 size-[36rem] -translate-x-1/2 opacity-15" />
          <div className="mx-auto grid max-w-6xl items-center gap-16 px-5 pb-24 pt-14 sm:px-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:pt-24">
            <div>
              <Eyebrow>Your AI job-search assistant</Eyebrow>
              <h1 className="mt-6 text-h1 font-extrabold sm:text-display">
                Find the jobs that <span className="text-brand">fit you</span>, and apply without
                the busywork.
              </h1>
              <p className="mt-6 max-w-[35rem] text-h3 font-normal leading-relaxed text-muted-foreground">
                FindMyJobs finds openings and the recruiters behind them, scores every job against
                your resume, and prepares tailored applications from your own Gmail. You approve
                everything before it goes out.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-3">
                <Cta to="/register">
                  Create your account
                  <ArrowRight className="size-4.5" aria-hidden="true" />
                </Cta>
                <Cta to="#features" quiet>
                  See what it does
                </Cta>
              </div>
              <ul className="mt-9 flex flex-wrap gap-x-6 gap-y-2.5 text-sm font-medium text-muted-foreground">
                {[
                  'Match score for every job',
                  'Tailored resume and cover letter',
                  'AI mock interviews',
                ].map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <span className="grid size-5 place-items-center rounded-full bg-success/15 text-success">
                      <Check className="size-3.5" aria-hidden="true" />
                    </span>
                    {item}
                  </li>
                ))}
              </ul>
            </div>
            <HeroPicture />
          </div>
        </section>

        {/* Feature index — a bento grid, one card per stage of a job search */}
        <section
          id="features"
          className="scroll-mt-16 border-y bg-muted/50"
          aria-labelledby="features-title"
        >
          <div className="mx-auto max-w-6xl px-5 py-24 sm:px-8">
            <SectionTitle
              id="features-title"
              eyebrow="Features"
              intro="From the first search to the final interview — one place, built around your resume."
              center
            >
              Everything a job search needs
            </SectionTitle>
            <div className="mt-14 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map(({ stage, icon: Icon, items }) => (
                <article
                  key={stage}
                  className="group rounded-2xl border bg-card p-6 shadow-card transition-all hover:-translate-y-0.5 hover:shadow-raised"
                >
                  <div className="flex items-center gap-3">
                    <span className="bg-brand grid size-11 shrink-0 place-items-center rounded-xl text-white shadow-card">
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <h3 className="text-h3 font-extrabold">{stage}</h3>
                  </div>
                  <dl className="mt-5 space-y-4">
                    {items.map(([title, text]) => (
                      <div key={title}>
                        <dt className="font-bold">{title}</dt>
                        <dd className="mt-0.5 text-sm text-muted-foreground">{text}</dd>
                      </div>
                    ))}
                  </dl>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* Spotlights */}
        <section
          className="mx-auto max-w-6xl space-y-28 px-5 py-28 sm:px-8"
          aria-label="Highlights"
        >
          <Spotlight
            eyebrow="Match score"
            title="Know which jobs are worth your time"
            text="Each job is compared with your resume and scored from 0 to 100, with the reasons behind the number."
            points={[
              'Breakdown by skills, experience, technology, education and location',
              'Apply, tailor first, or skip — a recommendation for every job',
              'Score a whole list at once; scores are reused, not recalculated',
            ]}
            picture={<ScorePicture />}
          />
          <Spotlight
            flip
            eyebrow="Outbox"
            title="Applications that wait for your yes"
            text="Tailored resume, cover letter and email are prepared for you and sent from your own Gmail — only after you approve."
            points={[
              'Edit any draft before approving it',
              'Daily limits and gaps between emails keep your account safe',
              'Follow-ups are drafted for you and cancelled when someone replies',
            ]}
            picture={<OutboxPicture />}
          />
          <Spotlight
            eyebrow="Interviews"
            title="Walk into the interview prepared"
            text="When an application reaches the interview stage, a prep pack is made for it. Then practise out loud."
            points={[
              'Likely questions and your own stories, written from your resume',
              'A voice mock interview tailored to the job',
              'A scored report with what went well and what to improve',
            ]}
            picture={<InterviewPicture />}
          />
        </section>

        {/* How it works — a real sequence, so it is numbered */}
        <section id="how" className="scroll-mt-16 border-y bg-muted/50" aria-labelledby="how-title">
          <div className="mx-auto max-w-6xl px-5 py-24 sm:px-8">
            <SectionTitle id="how-title" eyebrow="How it works" center>
              Five steps from resume to interview
            </SectionTitle>
            <ol className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-5">
              {STEPS.map(([title, text], index) => (
                <li key={title} className="rounded-2xl border bg-card p-5 shadow-card">
                  <span className="tabular bg-brand grid size-9 place-items-center rounded-full text-sm font-bold text-white">
                    {index + 1}
                  </span>
                  <h3 className="mt-4 font-extrabold">{title}</h3>
                  <p className="mt-1.5 text-sm text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Control and trust */}
        <section className="mx-auto max-w-6xl px-5 py-24 sm:px-8" aria-labelledby="control">
          <div className="grid items-start gap-12 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)]">
            <SectionTitle id="control" eyebrow="You stay in charge">
              It does the legwork. You make the calls.
            </SectionTitle>
            <dl className="grid gap-4 sm:grid-cols-2">
              {CONTROL.map(([Icon, title, text]) => (
                <div key={title} className="rounded-2xl border bg-card p-5 shadow-card">
                  <span className="grid size-10 place-items-center rounded-xl bg-accent text-accent-foreground">
                    <Icon className="size-5" aria-hidden="true" />
                  </span>
                  <dt className="mt-4 font-bold">{title}</dt>
                  <dd className="mt-1 text-sm text-muted-foreground">{text}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        {/* FAQ */}
        <section id="faq" className="scroll-mt-16" aria-labelledby="faq-title">
          <div className="mx-auto max-w-3xl px-5 pb-24 sm:px-8">
            <SectionTitle id="faq-title" eyebrow="Questions" center>
              Answers before you sign up
            </SectionTitle>
            <div className="mt-12 space-y-3">
              {FAQ.map(([question, answer]) => (
                <details
                  key={question}
                  className="group rounded-2xl border bg-card px-5 shadow-card open:shadow-raised"
                >
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-4 font-bold [&::-webkit-details-marker]:hidden">
                    {question}
                    <ChevronDown
                      aria-hidden="true"
                      className="size-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
                    />
                  </summary>
                  <p className="pb-5 text-base text-muted-foreground">{answer}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* Closing call to action */}
        <section className="mx-auto max-w-6xl px-5 pb-24 sm:px-8">
          <div className="bg-brand relative isolate flex flex-col items-start justify-between gap-8 overflow-hidden rounded-3xl px-8 py-14 text-white shadow-raised sm:flex-row sm:items-center sm:px-12">
            <span
              aria-hidden="true"
              className="absolute -right-16 -top-16 -z-10 size-72 rounded-full bg-white/10 blur-3xl"
            />
            <div>
              <p className="max-w-[32rem] text-h2 font-extrabold">
                Spend your time on interviews, not on copy‑pasting applications.
              </p>
              <p className="mt-3 text-base text-white">
                New accounts are reviewed before first use.
              </p>
            </div>
            <Link
              to="/register"
              className="inline-flex h-12 shrink-0 items-center gap-2 rounded-xl bg-white px-6 font-semibold text-slate-900 shadow-raised transition-transform hover:-translate-y-0.5"
            >
              Create your account
              <ArrowRight className="size-4.5" aria-hidden="true" />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t bg-card">
        <div className="mx-auto grid max-w-6xl gap-8 px-5 py-12 text-sm sm:grid-cols-[minmax(0,1fr)_auto] sm:px-8">
          <div>
            <BrandMark />
            <p className="mt-3 max-w-[24rem] text-muted-foreground">
              A job-search assistant that finds, scores and prepares — and lets you decide.
            </p>
          </div>
          <nav className="flex flex-wrap gap-x-6 gap-y-2 font-semibold" aria-label="Footer">
            <a href="#features" className="hover:text-primary">
              Features
            </a>
            <a href="#how" className="hover:text-primary">
              How it works
            </a>
            <a href="#faq" className="hover:text-primary">
              Questions
            </a>
            <Link to="/login" className="hover:text-primary">
              Sign in
            </Link>
            <Link to="/register" className="hover:text-primary">
              Create account
            </Link>
            <Link to="/privacy" className="hover:text-primary">
              Privacy
            </Link>
            <Link to="/terms" className="hover:text-primary">
              Terms
            </Link>
          </nav>
          <p className="text-muted-foreground sm:col-span-2">
            © {new Date().getFullYear()} FindMyJobs
          </p>
        </div>
      </footer>
    </div>
  )
}
