import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { publicBuildGuard } from './src/auth/publicBuild.mjs'

export default defineConfig({
  plugins: [react(), publicBuildGuard()],
  server: {
    port: 5173, open: false,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', rewrite: path => path.replace(/^\/api(?=\/)/, '') } },
  },
})
