/**
 * Single source of truth for site-wide facts, navigation and the route registry.
 */

export const ORG = {
  legalName: '10-8 Video Systems, LLC',
  name: '10-8 Video',
  tagline: 'Agency-owned video and evidence systems built for patrol',
  url: 'https://www.10-8video.com',
  phone: '1-931-297-2292',
  phoneHref: 'tel:19312972292',
  tollFree: '888-788-1048',
  tollFreeHref: 'tel:18887881048',
  email: 'sales@10-8video.com',
  emailHref: 'mailto:sales@10-8video.com',
  hours: 'Monday to Friday, 8 AM to 5 PM CST',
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
      { label: 'All systems', href: '/products', blurb: 'The complete Arsenal hardware lineup' },
      { label: 'In-Car Video System', href: '/products/arsenal-in-car', blurb: 'Multi-channel HD patrol recorder' },
      { label: 'MK2 Body Camera', href: '/products/arsenal-mk2-body-camera', blurb: 'Built for full-shift patrol wear' },
      { label: 'Multi-Camera Coverage', href: '/products/multi-camera-coverage', blurb: 'Match cameras to your fleet' },
      { label: 'Agency Storage Server', href: '/products/arsenal-storage-server', blurb: 'On-premise evidence vault' },
      { label: 'Downloads', href: '/downloads', blurb: 'Firmware, manuals, and drivers' },
    ],
  },
  {
    label: 'Software',
    href: '/evidence-management/on-premises-workflow',
    items: [
      { label: 'Arsenal Command', href: '/evidence-management/on-premises-workflow', blurb: 'Ingest, review, redact, and export' },
      { label: 'No Monthly Fees', href: '/body-cameras/no-monthly-fees', blurb: 'Core software ships with your gear' },
      { label: 'No Contracts', href: '/why-no-contracts', blurb: 'Own the hardware, keep the record' },
    ],
  },
  {
    label: 'Compare',
    href: '/compare/axon-alternative-for-small-agencies',
    items: [
      { label: '10-8 vs. Axon', href: '/compare/axon-alternative-for-small-agencies', blurb: 'Real numbers for smaller agencies' },
      { label: 'Small Departments', href: '/solutions/small-police-departments', blurb: 'Sized for real-world budgets' },
      { label: 'Five-Year Cost', href: '/why-no-contracts', blurb: 'Compare ownership against leasing' },
    ],
  },
  {
    label: 'Support',
    href: '/support',
    items: [
      { label: 'Support portal', href: '/support', blurb: 'Direct U.S. technical help' },
      { label: 'FAQs', href: '/support/faqs', blurb: 'Straight answers on gear and setup' },
      { label: 'How-to guides', href: '/support/how-to', blurb: 'Practical walkthroughs for staff' },
      { label: 'Manuals', href: '/support/manuals', blurb: 'Hardware and software guides' },
      { label: 'Warranty request', href: '/support/warranty-form', blurb: 'Fast parts and service' },
      { label: 'Video samples', href: '/samples', blurb: 'Unedited patrol footage' },
    ],
  },
  {
    label: 'Company',
    href: '/about',
    items: [
      { label: 'About', href: '/about', blurb: 'Started in the patrol car in 2008' },
      { label: 'Why 10-8', href: '/about/why-10-8', blurb: 'Built for agencies, not investors' },
      { label: 'Company facts', href: '/about/company-facts', blurb: 'Public record and company details' },
      { label: 'Agency deployments', href: '/agency-deployments', blurb: 'Departments running 10-8 in the field' },
      { label: 'Testimonials', href: '/testimonials', blurb: 'What chiefs and sheriffs say' },
      { label: 'Published coverage', href: '/about/published-coverage', blurb: 'Independent press and mentions' },
    ],
  },
];

export const LEGAL_LINKS: NavItem[] = [
  { label: 'Privacy Policy', href: '/privacy' },
  { label: 'Terms of Service', href: '/terms' },
];

export const QUOTE_HREF = '/order';

export const UTILITY_ROUTES = ['/thank-you', '/thank-you/warranty'] as const;
export const NOINDEX_ROUTES = ['/upload', '/thank-you', '/thank-you/warranty'] as const;
