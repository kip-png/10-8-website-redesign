/**
 * Single source of truth for site-wide facts, navigation and the route registry.
 * The nav, footer, sitemap and robots.txt are all generated from this file so
 * they cannot drift apart.
 */

export const ORG = {
  legalName: '10-8 Video Systems, LLC',
  name: '10-8 Video',
  tagline: 'The New Standard in Public Safety',
  url: 'https://www.10-8video.com',
  phone: '1-931-297-2292',
  phoneHref: 'tel:19312972292',
  tollFree: '888-788-1048',
  tollFreeHref: 'tel:18887881048',
  email: 'sales@10-8video.com',
  emailHref: 'mailto:sales@10-8video.com',
  hours: 'Monday - Friday, 8 AM - 5 PM CST',
  street: '1423 Huntsville HWY. Suite F',
  city: 'Fayetteville',
  region: 'TN',
  postal: '37334',
  country: 'US',
  founded: '2008',
} as const;

export type NavItem = { label: string; href: string; blurb?: string };
export type NavGroup = { label: string; href: string; items: NavItem[] };

export const NAV: NavGroup[] = [
  {
    label: 'Hardware',
    href: '/products',
    items: [
      { label: 'All systems', href: '/products', blurb: 'The full Arsenal hardware family' },
      { label: 'In-Car Video System', href: '/products/arsenal-in-car', blurb: 'Multi-channel MDVR' },
      { label: 'MK2 Body Camera', href: '/products/arsenal-mk2-body-camera', blurb: 'Worn by the officer' },
      { label: 'Multi-Camera Coverage', href: '/products/multi-camera-coverage', blurb: 'Build your configuration' },
      { label: 'Agency Storage Server', href: '/products/arsenal-storage-server', blurb: 'On-premise evidence' },
      { label: 'Downloads', href: '/downloads', blurb: 'Firmware, manuals, drivers' },
    ],
  },
  {
    label: 'Software',
    href: '/evidence-management/on-premises-workflow',
    items: [
      { label: 'Arsenal Command', href: '/evidence-management/on-premises-workflow', blurb: 'The work after the recording' },
      { label: 'No Monthly Fees', href: '/body-cameras/no-monthly-fees', blurb: 'Software included with hardware' },
      { label: 'No Contracts', href: '/why-no-contracts', blurb: 'Buy the system, own the evidence' },
    ],
  },
  {
    label: 'Compare',
    href: '/compare/axon-alternative-for-small-agencies',
    items: [
      { label: '10-8 vs. Axon', href: '/compare/axon-alternative-for-small-agencies', blurb: 'Side-by-side for smaller agencies' },
      { label: 'Small Departments', href: '/solutions/small-police-departments', blurb: 'Built for constrained budgets' },
      { label: 'Cost Calculator', href: '/why-no-contracts', blurb: 'Run your own five-year numbers' },
    ],
  },
  {
    label: 'Support',
    href: '/support',
    items: [
      { label: 'Support portal', href: '/support', blurb: 'Start here' },
      { label: 'FAQs', href: '/support/faqs', blurb: 'Common questions' },
      { label: 'How-to guides', href: '/support/how-to', blurb: 'Step by step' },
      { label: 'Manuals', href: '/support/manuals', blurb: 'Documentation' },
      { label: 'Warranty request', href: '/support/warranty-form', blurb: 'Parts and service' },
      { label: 'Video samples', href: '/samples', blurb: 'Evidence in action' },
    ],
  },
  {
    label: 'Company',
    href: '/about',
    items: [
      { label: 'About', href: '/about', blurb: 'Born in the front seat' },
      { label: 'Why 10-8', href: '/about/why-10-8', blurb: 'The difference' },
      { label: 'Company facts', href: '/about/company-facts', blurb: 'The record' },
      { label: 'Agency deployments', href: '/agency-deployments', blurb: 'Departments in the field' },
      { label: 'Testimonials', href: '/testimonials', blurb: 'Trusted by thousands' },
      { label: 'Published coverage', href: '/about/published-coverage', blurb: 'Press and references' },
    ],
  },
];

export const LEGAL_LINKS: NavItem[] = [
  { label: 'Privacy Policy', href: '/privacy' },
  { label: 'Terms of Service', href: '/terms' },
];

export const QUOTE_HREF = '/order';

/** Utility routes: excluded from nav, listed in the sitemap control group. */
export const UTILITY_ROUTES = ['/thank-you', '/thank-you/warranty'] as const;
/** Never listed in sitemap.xml, always noindex. */
export const NOINDEX_ROUTES = ['/upload', '/thank-you', '/thank-you/warranty'] as const;
