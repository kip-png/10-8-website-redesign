/**
 * Route registry. sitemap.xml and robots.txt are generated from this file plus
 * the content collections, so the sitemap can never drift from what actually
 * exists. Adding a page means adding one line here.
 */

export type RouteEntry = {
  path: string;
  priority: number;
  changefreq: 'daily' | 'weekly' | 'monthly' | 'yearly';
  /** Excluded from sitemap.xml and forced noindex. */
  noindex?: boolean;
};

export const ROUTES: RouteEntry[] = [
  { path: '/', priority: 1.0, changefreq: 'weekly' },

  // Hardware
  { path: '/products', priority: 0.9, changefreq: 'monthly' },
  { path: '/products/arsenal-in-car', priority: 0.9, changefreq: 'monthly' },
  { path: '/products/arsenal-mk2-body-camera', priority: 0.9, changefreq: 'monthly' },
  { path: '/products/multi-camera-coverage', priority: 0.8, changefreq: 'monthly' },
  { path: '/products/arsenal-storage-server', priority: 0.9, changefreq: 'monthly' },
  { path: '/downloads', priority: 0.7, changefreq: 'monthly' },

  // Software and ownership
  { path: '/evidence-management/on-premises-workflow', priority: 0.8, changefreq: 'monthly' },
  { path: '/body-cameras/no-monthly-fees', priority: 0.8, changefreq: 'monthly' },
  { path: '/why-no-contracts', priority: 0.8, changefreq: 'monthly' },

  // Section hubs. These exist because they are breadcrumb parents: without a
  // page at the parent path, every child's breadcrumb pointed at a dead URL.
  { path: '/compare', priority: 0.6, changefreq: 'monthly' },
  { path: '/solutions', priority: 0.6, changefreq: 'monthly' },
  { path: '/resources', priority: 0.6, changefreq: 'monthly' },
  { path: '/body-cameras', priority: 0.6, changefreq: 'monthly' },
  { path: '/evidence-management', priority: 0.6, changefreq: 'monthly' },

  // Comparison and solutions
  { path: '/compare/axon-alternative-for-small-agencies', priority: 0.8, changefreq: 'monthly' },
  { path: '/solutions/small-police-departments', priority: 0.8, changefreq: 'monthly' },
  { path: '/resources/law-enforcement-camera-procurement', priority: 0.7, changefreq: 'monthly' },
  { path: '/resources/camera-system-evaluation-checklist', priority: 0.7, changefreq: 'monthly' },

  // Support
  { path: '/support', priority: 0.7, changefreq: 'monthly' },
  { path: '/support/faqs', priority: 0.6, changefreq: 'monthly' },
  { path: '/support/how-to', priority: 0.6, changefreq: 'monthly' },
  { path: '/support/manuals', priority: 0.6, changefreq: 'monthly' },
  { path: '/support/warranty-form', priority: 0.5, changefreq: 'yearly' },
  { path: '/samples', priority: 0.6, changefreq: 'monthly' },

  // Company
  { path: '/about', priority: 0.8, changefreq: 'monthly' },
  { path: '/about/why-10-8', priority: 0.7, changefreq: 'monthly' },
  { path: '/about/company-facts', priority: 0.6, changefreq: 'monthly' },
  { path: '/about/published-coverage', priority: 0.6, changefreq: 'monthly' },
  { path: '/agency-deployments', priority: 0.8, changefreq: 'monthly' },
  { path: '/testimonials', priority: 0.7, changefreq: 'monthly' },

  // Conversion
  { path: '/contact', priority: 0.8, changefreq: 'yearly' },
  { path: '/order', priority: 0.9, changefreq: 'yearly' },

  // Blog
  { path: '/blog', priority: 0.6, changefreq: 'weekly' },

  // Legal
  { path: '/privacy', priority: 0.3, changefreq: 'yearly' },
  { path: '/terms', priority: 0.3, changefreq: 'yearly' },

  // Held back from search while they are unfinished or transactional.
  { path: '/upload', priority: 0.1, changefreq: 'yearly', noindex: true },
  { path: '/thank-you', priority: 0.1, changefreq: 'yearly', noindex: true },
  { path: '/thank-you/warranty', priority: 0.1, changefreq: 'yearly', noindex: true },
];

export const SITEMAP_ROUTES = ROUTES.filter((route) => !route.noindex);

/**
 * Paths that definitely render a page: the registry above, plus the two
 * collection-driven families and the root. Used by breadcrumbs so a parent crumb
 * only becomes a link when there is something at the other end of it.
 */
const STATIC = new Set(ROUTES.map((route) => route.path));

export function isKnownRoute(path: string): boolean {
  if (path === '/' || STATIC.has(path)) return true;
  // Collection-driven families.
  return path === '/blog' || path === '/agency-deployments';
}

