import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import tailwindcss from '@tailwindcss/vite';
import { loadEnv } from 'vite';

// Load root .env (parent dir) so the dev proxy can inject the shared API key,
// mirroring what nginx does in production.
const env = loadEnv(process.env.NODE_ENV || 'development', process.cwd() + '/..', '');
const apiKeyHeader = env.API_SECRET_KEY ? { 'X-API-Key': env.API_SECRET_KEY } : {};

export default defineConfig({
  integrations: [react()],
  vite: {
    plugins: [tailwindcss()],
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (id.includes('node_modules/react-dom') || id.includes('node_modules/react/')) return 'vendor-react';
            if (id.includes('node_modules/framer-motion')) return 'vendor-framer';
            if (id.includes('node_modules/lucide-react')) return 'vendor-icons';
          },
        },
      },
    },
  },
  server: {
    port: 4321,
    proxy: {
      // Local dev only — mirrors nginx's /api proxy in production so the
      // relative /api/... calls made by the widgets work in `npm run dev`.
      '/api': { target: 'http://localhost:8000', changeOrigin: true, headers: apiKeyHeader },
      '/mcp': { target: 'http://localhost:8000', changeOrigin: true, ws: true, headers: apiKeyHeader },
      '/ollama': {
        target: 'http://127.0.0.1:11434',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/ollama/, ''),
      },
      '/docs': { target: 'http://localhost:8000', changeOrigin: true, headers: apiKeyHeader },
      '/openapi.json': { target: 'http://localhost:8000', changeOrigin: true, headers: apiKeyHeader },
      '/v1': { target: 'http://localhost:8000', changeOrigin: true, headers: apiKeyHeader },
      '/health': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
});
