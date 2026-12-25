import { Link } from 'react-router'

import { PageHeader } from '@/components/common/PageHeader'
import { DigestCard } from '@/features/hunt/components/DigestCard'

/** Phase 20: today's digest (Phase 24: "Daily best matches") (its settings live in Settings). */
export default function DigestPage() {
  return (
    <>
      <PageHeader
        title="Daily best matches"
        description="Your best new matches every morning, on Home and by email."
        actions={
          <Link to="/settings" className="text-sm text-primary hover:underline">
            Digest settings →
          </Link>
        }
      />
      <div className="max-w-3xl">
        <DigestCard />
      </div>
    </>
  )
}
