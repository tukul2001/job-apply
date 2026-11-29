import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8016',
        changeOrigin: true,
      },
    },
  },
  build: {
    // Enable code splitting
    rollupOptions: {
      output: {
        // Split vendor chunks by type
        manualChunks: {
          // React and React DOM
          react: ['react', 'react-dom'],
          // UI components
          ui: ['lucide-react', 'recharts', 'react-beautiful-dnd'],
          // Utilities
          utils: ['date-fns', 'clsx', 'axios', '@tanstack/react-query'],
          // Routing
          router: ['react-router-dom'],
        },
        // Optimize chunk naming for better caching
        chunkFileNames: 'assets/[name]-[hash].js',
        entryFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
      },
    },
    // Reduce chunk warning limit
    chunkSizeWarningLimit: 1000,
    // Enable sourcemaps in production for better debugging
    sourcemap: true,
  },
})