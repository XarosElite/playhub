import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    // Small files are put inside the JavaScript. Not the game icons: there are too many.
    assetsInlineLimit: file => file.includes('/assets/games/') ? false : undefined,
  },
  server: {
    port: 4201,
    proxy: {
      "/api": {
        target: 'http://api:8000',
        ws: true
      }
    }
  }
})
