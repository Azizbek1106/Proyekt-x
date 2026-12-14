import { fileURLToPath, URL } from 'node:url'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

const backend = process.env.BACKEND_URL ?? 'http://localhost:8000'

export default defineConfig({
  // GitHub Pages serves the app under /<repo>/ (see .github/workflows/pages.yml)
  base: process.env.VITE_BASE ?? '/',
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    proxy: {
      '/api': backend,
      '/health': backend,
      '/ws': { target: backend.replace(/^http/, 'ws'), ws: true },
    },
  },
  // the on-device robot's worker imports the Python runtime as an ES module (src/lib/device/worker.ts)
  worker: { format: 'es' },
  build: { chunkSizeWarningLimit: 1200, sourcemap: false },
})
