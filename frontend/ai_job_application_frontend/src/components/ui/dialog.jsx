import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'
import { createPortal } from 'react-dom'

import { cn } from '@/lib/utils'

// Open dialogs, newest last: Escape closes only the top one.
const openDialogs = []
const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

/** Minimal accessible modal: Escape and backdrop close it, focus moves inside and stays there. */
export function Dialog({ open, onClose, title, description, children, className }) {
  const titleId = useId()
  const descriptionId = useId()
  const panelRef = useRef(null)
  // Keep the latest onClose without re-running the effect: callers usually pass an inline
  // arrow, and re-running moved the focus back to the first field on every keystroke
  // (found in Phase 14: typing a password jumped to the email field).
  const onCloseRef = useRef(onClose)
  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    if (!open) return undefined
    const previous = document.activeElement
    const focusable = panelRef.current?.querySelector(
      'input, textarea, select, button:not([data-dialog-close])',
    )
    focusable?.focus()
    const panel = panelRef.current
    openDialogs.push(panel)
    const onKeyDown = (event) => {
      if (openDialogs.at(-1) !== panel) return
      if (event.key === 'Escape') {
        onCloseRef.current()
        return
      }
      if (event.key !== 'Tab' || !panel) return
      // Keep keyboard focus inside the dialog.
      const items = [...panel.querySelectorAll(FOCUSABLE)]
      if (items.length === 0) return
      const first = items[0]
      const last = items.at(-1)
      if (
        event.shiftKey &&
        (document.activeElement === first || !panel.contains(document.activeElement))
      ) {
        event.preventDefault()
        last.focus()
      } else if (
        !event.shiftKey &&
        (document.activeElement === last || !panel.contains(document.activeElement))
      ) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      openDialogs.splice(openDialogs.indexOf(panel), 1)
      document.removeEventListener('keydown', onKeyDown)
      previous?.focus?.()
    }
  }, [open])

  if (!open) return null

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-overlay backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        className={cn(
          'relative w-full max-w-md rounded-2xl border bg-card p-6 text-card-foreground shadow-overlay',
          className,
        )}
      >
        <button
          type="button"
          data-dialog-close
          onClick={onClose}
          className="absolute right-3 top-3 rounded-lg p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground"
          aria-label="Close"
        >
          <X className="size-4" />
        </button>
        <h2 id={titleId} className="pr-8 text-base font-semibold">
          {title}
        </h2>
        {description && (
          <p id={descriptionId} className="mt-1 text-sm text-muted-foreground">
            {description}
          </p>
        )}
        <div className="mt-4">{children}</div>
      </div>
    </div>,
    document.body,
  )
}
