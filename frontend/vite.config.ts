import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // Relative base so the built dist/ works from any folder or static file server.
  base: './',
  // Demo mode shows the demo images from the backend folder (src/api/mockApi.ts).
  server: { fs: { allow: ['.', '../backend/assets/demo'] } },
});
