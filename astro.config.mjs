import { defineConfig } from 'astro/config';

// 10-8 Video Systems — static-first marketing site.
// Replaces the single hand-written homepage with a templated multi-page build.
// Output is fully static so `light.css` / `light.js` / model-viewer drop in unchanged
// and the result deploys to the existing host without a Node runtime.
export default defineConfig({
  site: 'https://www.10-8video.com',
  output: 'static',
  trailingSlash: 'ignore',
  build: {
    inlineStylesheets: 'auto',
  },
  compressHTML: true,
});
