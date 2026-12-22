import { useEffect } from 'react'

/** Close a popover (menu, panel) on Escape or on a click outside `containerRef`. */
export function useDismiss(open, containerRef, close) {
  useEffect(() => {
    if (!open) return undefined
    const onPointerDown = (event) => {
      if (!containerRef.current?.contains(event.target)) close()
    }
    const onKeyDown = (event) => event.key === 'Escape' && close()
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `close` is usually an inline arrow
  }, [open, containerRef])
}
