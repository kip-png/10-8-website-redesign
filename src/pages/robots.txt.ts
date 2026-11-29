import type { APIRoute } from 'astro';
import { SITEMAP_ROUTES } from '../lib/routes';

/**
 * Generated, not hand-maintained. The live site's sitemap lists /upload, which
 * tells search engines about a page that says it is "currently under
 * development". Anything marked noindex in the route registry is kept out here
 * too, so the two can never disagree.
 */
export const GET: APIRoute = () => {
  const body = `User-agent: *
Allow: /
Disallow: /thank-you
Disallow: /thank-you/warranty
Disallow: /upload

# Crawl-delay is deliberately omitted. The site is static and cheap to serve.

Sitemap: https://www.10-8video.com/sitemap.xml
`;

  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};

export const prerender = true;
