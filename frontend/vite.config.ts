import react from '@vitejs/plugin-react';
import type { ProxyOptions } from 'vite';
import { defineConfig } from 'vitest/config';

const apiPort = process.env.INNERGAMES_API_PORT ?? '8000';
const webPort = Number(process.env.INNERGAMES_WEB_PORT ?? '5173');

const api: ProxyOptions = {
  target: `http://127.0.0.1:${apiPort}`,
  configure: (proxy) => {
    // Vite answers 500 when the backend is down, the same as a broken result file. With 502 the
    // client can tell them apart (src/api/request.ts).
    proxy.on('error', (_error, _request, response) => {
      if ('writeHead' in response && !response.headersSent) {
        response
          .writeHead(502, { 'Content-Type': 'text/plain' })
          .end('The backend does not answer.');
      }
    });
  },
};

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: webPort, strictPort: true, proxy: { '/api': api } },
  preview: { host: '127.0.0.1', port: webPort, strictPort: true },
  test: {
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
    restoreMocks: true,
    unstubGlobals: true,
  },
});
