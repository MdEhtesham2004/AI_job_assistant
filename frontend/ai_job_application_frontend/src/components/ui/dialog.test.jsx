import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Dialog } from './dialog'

describe('Dialog', () => {
  it('keeps Tab inside the dialog', async () => {
    render(
      <>
        <button type="button">Behind</button>
        <Dialog open onClose={() => {}} title="Edit">
          <input aria-label="Name" />
          <button type="button">Save</button>
        </Dialog>
      </>,
    )
    expect(screen.getByLabelText('Name')).toHaveFocus()
    await userEvent.tab() // Save
    await userEvent.tab() // the close (X) button
    await userEvent.tab() // wraps to the first field, never "Behind"
    expect(screen.getByLabelText('Name')).toHaveFocus()
    await userEvent.tab({ shift: true })
    expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus() // wraps backwards
  })

  it('Escape closes only the dialog on top', async () => {
    const closeOuter = vi.fn()
    const closeInner = vi.fn()
    render(
      <>
        <Dialog open onClose={closeOuter} title="Outer">
          <button type="button">Outer button</button>
        </Dialog>
        <Dialog open onClose={closeInner} title="Inner">
          <button type="button">Inner button</button>
        </Dialog>
      </>,
    )
    await userEvent.keyboard('{Escape}')
    expect(closeInner).toHaveBeenCalledTimes(1)
    expect(closeOuter).not.toHaveBeenCalled()
  })
})
