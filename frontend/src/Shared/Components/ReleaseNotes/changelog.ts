import changelog from '../../../../CHANGELOG.md?raw';

export type Block =
  | { type: 'heading' | 'paragraph'; text: string }
  | { type: 'list'; items: string[] };

export interface Release {
  version: string;
  // The release date, or "unreleased".
  date: string;
  blocks: Block[];
}

/**
 * Reads CHANGELOG.md. Knows only the Markdown used there: ### headings,
 * paragraphs and lists, one line each. Text before the first version is left out.
 */
export function parseChangelog(markdown: string): Release[] {
  const releases: Release[] = [];
  for (const line of markdown.split(/\r?\n/)) {
    const version = /^## (\S+) \((.+)\)$/.exec(line);
    if (version) {
      releases.push({ version: version[1], date: version[2], blocks: [] });
      continue;
    }
    const blocks = releases[releases.length - 1]?.blocks;
    if (!blocks || !line.trim()) continue;
    if (line.startsWith('### ')) {
      blocks.push({ type: 'heading', text: line.slice(4) });
    } else if (line.startsWith('- ')) {
      const last = blocks[blocks.length - 1];
      if (last?.type === 'list') last.items.push(line.slice(2));
      else blocks.push({ type: 'list', items: [line.slice(2)] });
    } else {
      blocks.push({ type: 'paragraph', text: line });
    }
  }
  return releases;
}

/** Every release, newest first. */
export const releases = parseChangelog(changelog);

/** The version of PlayHub this page belongs to. */
export const version = releases[0].version;
