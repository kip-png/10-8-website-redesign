import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import { SITEMAP_ROUTES } from '../lib/routes';
import { ORG } from '../lib/site';

/**
 * Generated at build from the route registry plus every published content entry,
 * so a new page or post cannot be forgotten. The audit found /upload sitting in
 * the live sitemap while saying "under development" -- that cannot happen here
 * because a route is only in the registry once it exists.
 */
export const GET: APIRoute = async () => {
  const origin = ORG.url;

  const today = new Date().toISOString();

  const staticEntries = SITEMAP_ROUTES.map((route) => ({
    loc: `${origin}${route.path === '/' ? '/' : route.path}`,
    lastmod: today,
    changefreq: route.changefreq,
    priority: route.priority,
  }));

  const contentEntries: typeof staticEntries = [];
  for (const collection of ['blog', 'deployments'] as const) {
    try {
      const entries = await getCollection(collection, ({ data }) => data.draft !== true);
      for (const entry of entries) {
        const base = collection === 'blog' ? '/blog/' : '/agency-deployments/';
        contentEntries.push({
          loc: `${origin}${base}${entry.data.slug ?? entry.slug}`,
          lastmod: (entry.data.updated ?? entry.data.date ?? new Date()).toISOString?.() ?? today,
          changefreq: 'yearly',
          priority: collection === 'blog' ? 0.5 : 0.6,
        });
      }
    } catch {
      // Collection not populated yet; sitemap still valid for static routes.
    }
  }

  const all = [...staticEntries, ...contentEntries];

  const body = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${all
  .map(
    (entry) => `  <url>
    <loc>${entry.loc.replace(/&/g, '&amp;')}</loc>
    <lastmod>${entry.lastmod}</lastmod>
    <changefreq>${entry.changefreq}</changefreq>
    <priority>${entry.priority.toFixed(1)}</priority>
  </url>`,
  )
  .join('\n')}
</urlset>
`;

  return new Response(body, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8' },
  });
};
