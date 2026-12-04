import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// The production build is written straight into the Python package, which serves it.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../backend/media_remote/static',
    emptyOutDir: true,
    target: 'es2020',
  },
  server: {
    host: true,
    proxy: {
      '/api': 'http://127.0.0.1:8765',
      '/ws': { target: 'ws://127.0.0.1:8765', ws: true },
    },
  },
  test: { environment: 'node' },
})
