import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://kip-png.github.io',
  base: '/10-8-website-redesign',
  output: 'static',
  trailingSlash: 'ignore',
  build: {
    inlineStylesheets: 'auto',
  },
  compressHTML: true,
});
