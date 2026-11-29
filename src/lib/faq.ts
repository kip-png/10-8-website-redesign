/**
 * Parses the FAQ page markdown into question/answer pairs so the template can
 * render accordions instead of a wall of headings.
 *
 * Source shape (from the live site):
 *   ## Section
 *   ### Q: the question
 *   A: the answer
 *
 * A markdown wall of `###` headings meant an 800-word page of stacked text with
 * nothing scannable, and the section heading landed below the fold. Grouping and
 * collapsing fixes both without touching the copy.
 */

export interface FaqItem {
  question: string;
  answer: string;
}

export interface FaqGroup {
  title: string;
  items: FaqItem[];
}

const stripPrefix = (value: string, prefix: string) =>
  value.toLowerCase().startsWith(prefix.toLowerCase())
    ? value.slice(prefix.length).trim()
    : value;

export function parseFaq(body: string): FaqGroup[] {
  const groups: FaqGroup[] = [];
  let current: FaqGroup | null = null;
  let item: FaqItem | null = null;

  for (const rawLine of body.split('\n')) {
    const line = rawLine.trim();

    if (line.startsWith('## ')) {
      current = { title: line.slice(3).trim(), items: [] };
      groups.push(current);
      item = null;
      continue;
    }

    if (line.startsWith('### ')) {
      if (!current) {
        current = { title: 'Questions', items: [] };
        groups.push(current);
      }
      item = { question: stripPrefix(line.slice(4).trim(), 'Q:'), answer: '' };
      current.items.push(item);
      continue;
    }

    if (!line || !item) continue;
    const text = stripPrefix(line, 'A:');
    item.answer = item.answer ? `${item.answer} ${text}` : text;
  }

  return groups.filter((group) => group.items.length > 0);
}
