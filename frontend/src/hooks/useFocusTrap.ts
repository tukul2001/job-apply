import { useEffect, useRef, type RefObject } from 'react'

/**
 * Custom hook for implementing focus trap functionality.
 * Traps focus within a container element for accessible modals and dialogs.
 * Based on the "roving tabindex" pattern for keyboard navigation.
 */
export function useFocusTrap(
  containerRef: RefObject<HTMLElement>,
  active: boolean = true
) {
  const previouslyFocusedElement = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!active || !containerRef.current) {
      return
    }

    const container = containerRef.current
    previouslyFocusedElement.current = document.activeElement as HTMLElement

    // Get all focusable elements within the container
    const focusableElements = container.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    )

    if (focusableElements.length === 0) {
      container.setAttribute('tabindex', '-1')
      container.focus()
      return
    }

    // First and last focusable elements for loop
    const firstFocusable = focusableElements[0]
    const lastFocusable = focusableElements[focusableElements.length - 1]

    // Focus the first element
    firstFocusable.focus()

    // Handle Tab key for focus wrapping
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Tab') {
        if (e.shiftKey) {
          // Shift + Tab: move to previous element
          if (document.activeElement === firstFocusable) {
            e.preventDefault()
            lastFocusable.focus()
          }
        } else {
          // Tab: move to next element
          if (document.activeElement === lastFocusable) {
            e.preventDefault()
            firstFocusable.focus()
          }
        }
      } else if (e.key === 'Escape') {
        // Escape key - allow parent to handle (e.g., close modal)
        // Don't prevent default here, let the parent handle it
      }
    }

    container.addEventListener('keydown', handleKeyDown)

    // Cleanup function
    return () => {
      container.removeEventListener('keydown', handleKeyDown)
      // Restore focus to previously focused element
      if (previouslyFocusedElement.current) {
        previouslyFocusedElement.current.focus()
      }
    }
  }, [containerRef, active])
}

/**
 * Hook to handle Escape key press on a specific element
 */
export function useEscapeKey(handler: () => void) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handler()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [handler])
}

export default useFocusTrap