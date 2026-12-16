import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev: UI on 127.0.0.1:8080 proxies /api to Spring Boot on 127.0.0.1:8081. Packaged mode serves both from port 8080.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '127.0.0.1', port: 8080, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8081' } },
  build: { outDir: 'dist', sourcemap: false },
})
