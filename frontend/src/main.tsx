import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

// Create query client with optimizations
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Retry failed queries 2 times
      retry: 2,
      // Retry delay increases exponentially
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
      // Refetch on window focus
      refetchOnWindowFocus: false,
      // Disable refetch on reconnect
      refetchOnReconnect: false,
      // Stale time - data is fresh for 5 minutes
      staleTime: 5 * 60 * 1000,
    },
    mutations: {
      // Retry failed mutations 2 times
      retry: 2,
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
    },
  },
})

// Report Web Vitals using onCLS, onLCP, etc.
async function reportWebVitals(onPerfEntry: any) {
  try {
    const webVitals = await import('web-vitals')
    webVitals.onCLS(onPerfEntry)
    webVitals.onFCP(onPerfEntry)
    webVitals.onLCP(onPerfEntry)
    webVitals.onTTFB(onPerfEntry)
  } catch (e) {
    // web-vitals not available, skip
  }
}

// Initialize performance tracking
function initPerformanceMonitoring() {
  if (typeof window !== 'undefined' && performance) {
    // Mark navigation start for better timing
    if (!performance.getEntriesByType('navigation').length) {
      performance.mark('navigation-start')
    }

    // Log metrics in development
    if (import.meta.env.DEV) {
      window.addEventListener('load', () => {
        setTimeout(() => {
          console.log('[Performance]', {
            navigation: performance.getEntriesByType('navigation')[0],
            resources: performance.getEntriesByType('resource').length,
          })
        }, 100)
      })
    }
  }
}

initPerformanceMonitoring()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </BrowserRouter>
  </React.StrictMode>,
)

// Report Web Vitals
reportWebVitals((metric: any) => {
  if (import.meta.env.DEV) {
    console.log('[Web Vital]', metric)
  }
})