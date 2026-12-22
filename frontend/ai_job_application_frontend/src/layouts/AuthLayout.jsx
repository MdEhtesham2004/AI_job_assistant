import { MailCheck, ShieldCheck, Target } from 'lucide-react'
import { Link, Outlet } from 'react-router'

import { BrandMark } from './BrandMark'

const POINTS = [
  [Target, 'Every job is scored against your resume, so you see the good fits first.'],
  [MailCheck, 'Recruiter contacts come from public hiring posts, with the post as proof.'],
  [
    ShieldCheck,
    'Emails, resumes and cover letters are drafted for you — nothing is sent until you approve it.',
  ],
]

/** Sign-in, registration and "awaiting approval": what the product does, then the form. */
export function AuthLayout() {
  return (
    <div className="grid min-h-screen lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="bg-brand relative isolate flex flex-col justify-between overflow-hidden px-6 py-8 text-white sm:px-12 lg:py-14">
        {/* Soft light shapes behind the copy (decorative). */}
        <span
          aria-hidden="true"
          className="absolute -right-24 -top-24 -z-10 size-96 rounded-full bg-white/10 blur-3xl"
        />
        <span
          aria-hidden="true"
          className="absolute -bottom-32 -left-20 -z-10 size-96 rounded-full bg-white/10 blur-3xl"
        />
        <Link to="/" className="w-fit rounded-lg">
          <BrandMark inverted />
        </Link>
        <div className="my-10 max-w-[30rem] lg:my-0">
          <h1 className="text-h1 font-extrabold">
            Find the jobs that fit you, and apply without the busywork.
          </h1>
          <ul className="mt-10 hidden space-y-5 lg:block">
            {POINTS.map(([Icon, text]) => (
              <li key={text} className="flex gap-4">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/15 ring-1 ring-white/25">
                  <Icon className="size-5" aria-hidden="true" />
                </span>
                <span className="pt-2 text-base text-white">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="hidden text-sm text-white lg:block">
          New accounts are reviewed before first use.
        </p>
      </section>
      <main className="flex items-start justify-center px-4 py-10 lg:items-center">
        <div className="w-full max-w-md">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
