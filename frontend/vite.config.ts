import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Dev: /api đi qua proxy tới backend FastAPI (uvicorn cổng 8000), khỏi lo CORS.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': { target: process.env.VITE_AGENT_URL || 'http://127.0.0.1:8000', changeOrigin: true },
      // ClinLoop: khối thu nhận giọng nói (VoiceForm, dịch vụ riêng) — /vf/* → backend V2T, bỏ tiền tố /vf.
      '/vf': {
        target: process.env.VITE_V2T_URL || 'http://127.0.0.1:8090',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/vf/, ''),
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('@assistant-ui')) {
              return 'vendor-assistant-ui'
            }
            if (id.includes('lucide-react')) {
              return 'vendor-icons'
            }
            return 'vendor-core'
          }
        },
      },
    },
  },
})
