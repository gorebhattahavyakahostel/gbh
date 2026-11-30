import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// The Flask backend listens on PORT (default 5000, see backend/.env.example).
// Override the proxy target with VITE_API_PROXY_TARGET if you run it elsewhere.
const apiTarget = process.env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:5000';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        secure: false,
      },
    },
  },
});
