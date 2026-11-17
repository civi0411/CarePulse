import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Dev: /api đi qua proxy tới backend FastAPI (uvicorn cổng 8000), khỏi lo CORS.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { '/api': { target: process.env.VITE_AGENT_URL || 'http://localhost:8000', changeOrigin: true } },
  },
})
