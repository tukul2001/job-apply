import { useEffect, useState } from 'react'

export interface WebVitals {
  CLS: number | null  // Cumulative Layout Shift
  FID: number | null  // First Input Delay
  FCP: number | null  // First Contentful Paint
  LCP: number | null  // Largest Contentful Paint
  TTFB: number | null // Time to First Byte
}

export interface PerformanceMetrics {
  webVitals: WebVitals
  navigationEntries: PerformanceNavigationTiming[]
  resourceTiming: PerformanceResourceTiming[]
}

// Store metrics for debugging/analytics
let metricsCache: PerformanceMetrics | null = null

export function usePerformanceMonitoring() {
  const [metrics, setMetrics] = useState<PerformanceMetrics | null>(metricsCache)
  const [loadComplete, setLoadComplete] = useState(false)

  useEffect(() => {
    // Skip if not in browser or in development mode
    if (typeof window === 'undefined' || !window.performance) {
      return
    }

    const handleLoad = () => {
      // Get navigation timing
      const navigationEntries = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[]

      // Get resource timing
      const resourceEntries = performance.getEntriesByType('resource') as PerformanceResourceTiming[]

      // Calculate web vitals
      const webVitals: WebVitals = {
        CLS: getCLS(),
        FID: getFID(),
        FCP: getFirstPaint(),
        LCP: getLCP(),
        TTFB: getTTFB(),
      }

      metricsCache = {
        webVitals,
        navigationEntries,
        resourceTiming: resourceEntries,
      }

      setMetrics(metricsCache)
      setLoadComplete(true)
    }

    // Wait for load event
    if (document.readyState === 'complete') {
      handleLoad()
    } else {
      window.addEventListener('load', handleLoad)
    }

    return () => {
      window.removeEventListener('load', handleLoad)
    }
  }, [])

  return { metrics, loadComplete }
}

// Get Cumulative Layout Shift score
function getCLS(): number | null {
  if (!('PerformanceObserver' in window)) return null

  let clsValue = 0

  try {
    const observer = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        const layoutShiftEntries = entry as any
        if (!layoutShiftEntries.hadRecentInput) {
          clsValue += layoutShiftEntries.value
        }
      }
    })

    observer.observe({ type: 'layout-shift', buffered: true })

    // Clean up after 5 seconds
    setTimeout(() => observer.disconnect(), 5000)
  } catch {
    return null
  }

  return clsValue
}

// Get First Input Delay
function getFID(): number | null {
  if (!('PerformanceObserver' in window)) return null

  return new Promise((resolve) => {
    try {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        if (entries.length > 0) {
          const firstEntry = entries[0] as any
          resolve(firstEntry.processingStart - firstEntry.startTime)
          observer.disconnect()
        }
      })

      observer.observe({ type: 'first-input', buffered: true })
    } catch {
      resolve(null)
    }
  }) as unknown as number | null
}

// Get First Contentful Paint
function getFirstPaint(): number | null {
  if (!('PerformanceObserver' in window)) {
    const paint = performance.getEntriesByType('paint').find(e => e.name === 'first-contentful-paint')
    return paint ? paint.startTime : null
  }

  return new Promise((resolve) => {
    try {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        if (entries.length > 0) {
          resolve(entries[0].startTime)
          observer.disconnect()
        }
      })

      observer.observe({ type: 'paint', buffered: true })
    } catch {
      resolve(null)
    }
  }) as unknown as number | null
}

// Get Largest Contentful Paint
function getLCP(): number | null {
  if (!('PerformanceObserver' in window)) return null

  return new Promise((resolve) => {
    try {
      let lcpValue: number | null = null

      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries()
        const lastEntry = entries[entries.length - 1]
        lcpValue = lastEntry.startTime
      })

      observer.observe({ type: 'largest-contentful-paint', buffered: true })

      // Resolve after 5 seconds
      setTimeout(() => {
        resolve(lcpValue)
        observer.disconnect()
      }, 5000)
    } catch {
      resolve(null)
    }
  }) as unknown as number | null
}

// Get Time to First Byte
function getTTFB(): number | null {
  const navigation = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
  return navigation ? navigation.responseStart - navigation.fetchStart : null
}

// Log metrics for debugging
export function logPerformanceMetrics() {
  if (metricsCache) {
    console.log('[Performance Metrics]', {
      webVitals: metricsCache.webVitals,
      navigation: metricsCache.navigationEntries[0],
      resourcesCount: metricsCache.resourceTiming.length,
    })
  }
}

// Export a function to report metrics (e.g., to analytics)
export function reportMetrics(callback: (metrics: PerformanceMetrics) => void) {
  if (metricsCache) {
    callback(metricsCache)
  } else {
    window.addEventListener('load', () => {
      if (metricsCache) {
        callback(metricsCache)
      }
    })
  }
}