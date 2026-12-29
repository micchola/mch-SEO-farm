import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://mch-one.vercel.app',
  output: 'static',
  build: {
    inlineStylesheets: 'always',
  },
  vite: {
    assetsInclude: ['**/*.md'],
  },
});
