import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

/**
 * Content collections. The blog collection is what makes 93 legacy posts a
 * template job instead of 93 hand-built pages: one layout, one frontmatter
 * contract, all content as markdown.
 */

const blog = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/blog' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    author: z.string().default('10-8 Video'),
    /** Canonical slug. Preserves the live URL so no redirect is needed. */
    slug: z.string().optional(),
    ogImage: z.string().default('/og/default.png'),
    tags: z.array(z.string()).default([]),
    /** Stale posts are kept for their long-tail SEO but pulled from the index. */
    noindex: z.boolean().default(false),
    draft: z.boolean().default(false),
  }),
});

const deployments = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/deployments' }),
  schema: z.object({
    title: z.string(),
    agency: z.string(),
    state: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    slug: z.string().optional(),
    ogImage: z.string().default('/og/agency-deployments.png'),
    /** Reported configuration, exactly as the live page frames it. */
    configuration: z.array(z.object({ label: z.string(), value: z.string() })).default([]),
    takeaway: z.array(z.string()).default([]),
    questions: z.array(z.string()).default([]),
    products: z.array(z.object({ label: z.string(), href: z.string() })).default([]),
    sources: z.array(z.object({ label: z.string(), href: z.string() })).default([]),
    noindex: z.boolean().default(false),
    draft: z.boolean().default(false),
  }),
});

const pages = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/pages' }),
  schema: z.object({
    route: z.string(),
    /** Layout family. See src/layouts/kinds/. */
    kind: z.enum([
      'prose', 'product', 'comparison', 'facts', 'resource', 'faq',
      'form', 'downloads', 'samples', 'testimonials', 'listing', 'hub', 'legal',
    ]),
    title: z.string(),
    description: z.string(),
    ogImage: z.string().optional(),
    words: z.number().optional(),
    /** Optional override for the primary action shown under the page header. */
    ctaLabel: z.string().optional(),
    ctaHref: z.string().optional(),
    noindex: z.boolean().default(false),
  }),
});

export const collections = { blog, deployments, pages };
