import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import tailwindcss from '@tailwindcss/vite';
import { loadEnv } from 'vite';

// Load root .env (parent dir) so the dev proxy can inject the shared API key
// on the token-minting endpoint only, mirroring nginx in production.
const env = loadEnv(process.env.NODE_ENV || 'development', process.cwd() + '/..', '');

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
      // The shared API key is injected for the token-minting endpoint only;
      // everything else authenticates with the signed X-User-Token.
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on('proxyReq', (proxyReq, req) => {
            if (env.API_SECRET_KEY && req.url?.startsWith('/api/v1/auth/issue-token')) {
              proxyReq.setHeader('X-API-Key', env.API_SECRET_KEY);
            }
          });
        },
      },
      '/mcp': { target: 'http://localhost:8000', changeOrigin: true, ws: true },
      '/ollama': {
        target: 'http://127.0.0.1:11434',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/ollama/, ''),
      },
      '/docs': { target: 'http://localhost:8000', changeOrigin: true },
      '/openapi.json': { target: 'http://localhost:8000', changeOrigin: true },
      '/v1': { target: 'http://localhost:8000', changeOrigin: true },
      '/health': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
});
