import { defineConfig, searchForWorkspaceRoot } from 'vite';
import { fileURLToPath } from 'node:url';

import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [tailwindcss()],
  server: {
    host: '127.0.0.1',
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), fileURLToPath(new URL('../../docs/design', import.meta.url))] },
    proxy: { '/api': process.env.CARELOOP_API_URL || 'http://127.0.0.1:8000' },
  },
});
